#!/usr/bin/env node
// AIME daemon: GUI + OpenAI-compatible API (for Open WebUI) + project/model router + jobs + LAN peers.
import fs from 'node:fs'; import path from 'node:path'; import { randomUUID, timingSafeEqual } from 'node:crypto'
import os from 'node:os'; import { execFileSync } from 'node:child_process'; import { fileURLToPath } from 'node:url'
import http from 'node:http'
import { loadGlobal, loadProject, initProject, CONFIG_DIR, DATA_DIR, asModel, handoffModel, existingClientJob } from './config.mjs'
import { Router, isAgentModel } from './router.mjs'; import { Peers, loadAvg, statusForSaved } from './peers.mjs'
import { resolveProjectDir, safeRepoUrl, readJsonBody, localGate, peerPortEnabled, peerPathAllowed, peerHostAllowed, peerAllowlist, parsePeerInput, peerTargetError, ownLanAddresses, LOCAL_HOST, PEER_PORT, readOnlyJob, isListedProject, readClientUid, peerCompletionAllowed, agentModelId as startsAgentJob } from './guard.mjs'
import { listenPeer, peerFetch, clearHandshakeFailures, lockedOutPeers, peerFailureKind, peerResultMessage } from './peerlink.mjs'
import { discoveryOwnAddresses, keyFingerprint, scanLan, scanResponse, startBeacon } from './peerscan.mjs'
import { writePatch, runDsh, isComplete, unparsedToolCall, expectsWrittenFile, CONTINUE_PROMPT, isConversational, CHAT_SYSTEM, isAdminTask, requestedTests, missingRequestedTests } from './dsh.mjs'
const M_isConv = t => isConversational(t); import { proxyWithRepair, scrubFakeClaims } from './toolfix.mjs'; import { checkProject, runStatus, isNetworkError, NO_NET_NOTE, CODE_FILE, SMALL_MODEL_B } from './verify.mjs'; import { progressLine } from './progress.mjs'
import * as catalog from './catalog.mjs'; import { post, trackAbort, abortTracked } from './http.mjs'; import * as M from './models.mjs'; import * as deps from './deps.mjs'
import { planWork, fallbackToLocal } from './balance.mjs'
import * as H from './hardware.mjs'
import { buildId } from './buildid.mjs'
import { loadSessionToken, bearerMatches, tokenEquals, cookieValue, newJobToken } from './apitoken.mjs'
import { appendAudit, splitRootRequests } from './rootqueue.mjs'
import { pairingAcceptable, pairingProblem, newPairingSecret } from './pairing.mjs'
import { goRequest, statusRequest, chooseGoModel, dedupeChain, chatPrefix, summaryWithSteps, tidySummary, formatJobLog, jobLogName, LIGHT_PEER_TIMEOUT_MS, activeJobReport, taskFromOffer, wantsNewProject } from './jobtext.mjs'
import { discoverResult, parseHfModels, hfSearchTerms, hfRepoId, readHfCache, writeHfCache, pullAllowed, formatPullLine, removalPlan } from './discover.mjs'
import { formatLocal } from './localtime.mjs'
import { readMemoryNotes, withMemory } from './memory.mjs'
import { jobsDir } from './jobsdir.mjs'
import { socketPath, pairingSecretPath } from './apitoken.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const cfg = loadGlobal()
fs.mkdirSync(cfg.projectsRoot, { recursive: true })
// 2.0.3: remove EMPTY folders with {placeholder} names left by older versions (for example a project's "{app}" folder).
function cleanPlaceholderFolders(root) {
  const removed = []
  const tryRemove = full => { try { if (!fs.readdirSync(full).length) { fs.rmdirSync(full); removed.push(full) } } catch { /* not empty or gone */ } }
  let top = []
  try { top = fs.readdirSync(root, { withFileTypes: true }) } catch { return removed }
  for (const p of top) {
    if (!p.isDirectory() || p.isSymbolicLink()) continue
    const pdir = path.join(root, p.name)
    if (/[{}]/.test(p.name)) { tryRemove(pdir); continue }
    let kids = []
    try { kids = fs.readdirSync(pdir, { withFileTypes: true }) } catch { continue }
    for (const d of kids) if (d.isDirectory() && !d.isSymbolicLink() && /[{}]/.test(d.name)) tryRemove(path.join(pdir, d.name))
  }
  return removed
}
for (const f of cleanPlaceholderFolders(cfg.projectsRoot)) console.log(`removed empty placeholder folder ${f}`)
const jobs = new Map()
const pullState = { model: '', lines: [], done: true, error: '' }
const pullQueue = []
let pullActive = false
function enqueuePull(model) {
  pullQueue.push(model)
  pullState.done = false
  if (!pullActive) pumpPull()
}
function pumpPull() {
  if (pullActive) return
  const model = pullQueue.shift()
  if (!model) { pullState.done = true; return }
  pullActive = true
  pullState.model = model
  pullState.done = false
  pullState.error = ''
  pullState.lines.push('Starting download of ' + model)
  readPull(model).catch(e => {
    pullState.error = e.message || String(e)
    pullState.lines.push('Download failed: ' + pullState.error)
  }).finally(() => {
    pullActive = false
    if (!pullState.error) pullState.lines.push('Download finished: ' + model)
    if (pullState.lines.length > 400) pullState.lines.splice(0, pullState.lines.length - 400)
    if (pullQueue.length) pumpPull()
    else pullState.done = true
  })
}
async function readPull(model) {
  const res = await fetch(ollamaBase() + '/api/pull', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ model, stream: true }),
  })
  if (!res.ok || !res.body) {
    pullState.error = 'HTTP ' + res.status
    pullState.lines.push('Download failed: ' + pullState.error)
    return
  }
  const reader = res.body.getReader()
  const dec = new TextDecoder()
  let buf = ''
  while (true) {
    const step = await reader.read()
    if (step.done) break
    buf += dec.decode(step.value, { stream: true })
    let nl
    while ((nl = buf.indexOf('\n')) >= 0) {
      const line = buf.slice(0, nl).trim()
      buf = buf.slice(nl + 1)
      if (!line) continue
      let obj = { status: line }
      try { obj = JSON.parse(line) } catch { /* status text */ }
      const text = formatPullLine(obj)
      if (text) pullState.lines.push(text)
      if (pullState.lines.length > 400) pullState.lines.splice(0, pullState.lines.length - 400)
      if (obj && obj.error) {
        pullState.error = String(obj.error)
        return
      }
    }
  }
}
// A crash must never take running work or open streams with it: log and keep serving.
process.on('unhandledRejection', e => console.error('unhandledRejection:', e?.stack || e))
process.on('uncaughtException', e => { console.error('uncaughtException:', e?.stack || e); for (const j of jobs.values()) if (isActive(j)) saveJob(j); process.exit(1) })

// ---------- job persistence: results survive client disconnects and daemon restarts ----------
const JOBS_DIR = process.env.AIME_JOBS_DIR || jobsDir(DATA_DIR); fs.mkdirSync(JOBS_DIR, { recursive: true, mode: 0o700 }); try { fs.chmodSync(JOBS_DIR, 0o700) } catch { /* already private */ }
const saveJob = job => { try { const { subs, files, proc, _decide, _savedAs, ...j } = job; j.files = files ? [...files] : undefined; j.events = j.events.slice(-400); const file = path.join(JOBS_DIR, job.id + '.json'); fs.writeFileSync(file, JSON.stringify(j), { mode: 0o600 }); try { fs.chmodSync(file, 0o600) } catch { /* mode flag */ } job._savedAs = job.status } catch {} }
const sessionToken = () => loadSessionToken()
sessionToken()
const jobTokens = new Map()
for (const f of fs.existsSync(JOBS_DIR) ? fs.readdirSync(JOBS_DIR) : []) {
  try {
    const j = JSON.parse(fs.readFileSync(path.join(JOBS_DIR, f), 'utf8')); j.files = new Map(j.files || [])
    if (j.status === 'running' || j.status === 'pending') { j.status = 'interrupted'; j.result = (j.result || j.lastText || '') + '\n\n(The AIME daemon restarted while this job was running; work done so far is in the project folder.)'; j.events.push({ type: 'error', text: 'daemon restarted' }) }
    jobs.set(j.id, j)
  } catch {}
}
setInterval(() => { for (const j of jobs.values()) if (isActive(j) || j._savedAs !== j.status) saveJob(j) }, 5000).unref()
setInterval(() => expireRootRequests(), 30000).unref()
const running = () => [...jobs.values()].filter(j => j.status === 'running').length   // 'busy' for peers = running agents (pending jobs hold no model)
let router
const peers = new Peers(cfg)
router = new Router(cfg, peers)

const ollamaBase = () => cfg.providers.ollama.baseURL.replace(/\/v1\/?$/, '')
let hardware = null
let thermalHistory = []
let thermalPause = false
let thermalParallel = null
let hardwareCheck = null
function loadHardware() {
  let cached = null
  try { cached = JSON.parse(fs.readFileSync(path.join(DATA_DIR, 'hardware-profile.json'), 'utf8')) } catch { cached = null }
  let profile = null
  try { profile = H.readMachine() } catch { profile = null }
  if (!profile) profile = cached || { capturedAt: Date.now(), cpu: {}, ram: {}, swap: {}, gpus: [], temps: {} }
  let marker = ''
  try { marker = fs.readFileSync(path.join(DATA_DIR, 'hardware-check.active'), 'utf8').trim() } catch { marker = '' }
  if (marker) {
    const unsafe = H.unsafeAfterCrash(marker)
    profile = { ...profile, uncleanTier: unsafe.uncleanTier, limits: unsafe.limits, unsafe: true }
  } else if (cached?.limits) {
    profile = { ...profile, limits: profile.limits || cached.limits, uncleanTier: profile.uncleanTier || cached.uncleanTier || null }
  }
  try { fs.mkdirSync(DATA_DIR, { recursive: true }); fs.writeFileSync(path.join(DATA_DIR, 'hardware-profile.json'), JSON.stringify(profile)) } catch { /* the profile still lives in memory */ }
  hardware = profile
  return profile
}
function hardwarePublic() {
  let profile = hardware || loadHardware()
  try {
    profile = H.applyLiveSwap(profile, H.readSwap())
    if (hardware) hardware = profile
  } catch { /* keep the swap reading from startup */ }
  return { cpu: profile.cpu, ram: profile.ram, swap: profile.swap, gpus: profile.gpus, temps: profile.temps, limits: profile.limits || null, uncleanTier: profile.uncleanTier || null, text: H.profileText(profile), pause: thermalPause }
}
function cachedTps() {
  try { return Number(JSON.parse(fs.readFileSync(path.join(DATA_DIR, 'bench.json'), 'utf8')).tokensPerSec) || 0 } catch { return 0 }
}
const selfInfo = async () => ({ ...M.memInfo(), swap: M.swapInfo(), reclaimGB: +(await M.loadedModels(ollamaBase())).reduce((a, m) => a + m.sizeGB, 0).toFixed(1), name: cfg.nodeName, version: '2.0.3', build: buildId(), defaultProvider: 'ollama', platform: process.platform,
  cpuThreads: os.cpus().length, tokensPerSec: cachedTps(), hardware: hardwarePublic(),
  models: (await router.localModels()).filter(m => !m.provider.startsWith('peer:')), busy: running(), load: +loadAvg().toFixed(2) })

// ---------- projects ----------
const projectDir = name => resolveProjectDir(cfg.projectsRoot, name)
function listProjects() {
  return fs.readdirSync(cfg.projectsRoot, { withFileTypes: true }).filter(d => d.isDirectory() && isListedProject(d.name) && !fs.existsSync(path.join(cfg.projectsRoot, d.name, '.aime', 'hidden')))
    .map(d => { const p = loadProject(path.join(cfg.projectsRoot, d.name), cfg); return { name: d.name, model: p.model, runOn: p.runOn, fallbacks: p.fallbacks } })
}

// ---------- jobs ----------
function pickNode(project) {
  if (project.runOn === 'local') return null
  if (project.runOn !== 'auto') return project.runOn
  // auto: stay local unless we're busy and an idle peer advertises the project's model
  if (running() === 0) return null
  const p = peers.list().filter(p => !p.busy && (p.models || []).some(m => m.model === project.model.model)).sort((a, b) => a.load - b.load)[0]
  return p ? p.name : null
}

function emit(job, ev) { if (ev && ev.at == null) ev.at = Date.now(); job.events.push(ev); if (job.events.length > 2000) job.events.shift(); job.subs?.forEach(f => f(ev)); if (ev?.type === 'error') writeJobLog(job) }
function markEnded(job) { if (job && !job.ended) job.ended = Date.now() }
function jobLogFile(job) {
  return path.join(projectDir(job.project), '.aime', jobLogName(job.id))
}
function writeJobLog(job) {
  try {
    const file = jobLogFile(job)
    fs.mkdirSync(path.dirname(file), { recursive: true })
    fs.writeFileSync(file, formatJobLog(job, formatLocal), { mode: 0o600 })
    try { fs.chmodSync(file, 0o600) } catch { /* mode flag */ }
  } catch { /* the GUI still shows job.result */ }
}
function failJob(job, text) {
  job.status = 'error'
  job.complete = false
  markEnded(job)
  job.result = text || job.result || 'The job failed before it recorded a result.'
  emit(job, { type: 'error', text: job.result })
  writeJobLog(job)
  saveJob(job)
  return job
}


// ---------- auto routing helpers ----------
async function prepareLocal(m) {        // unload whatever else is loaded, return the model id to use for agent runs
  if (m.provider === 'ollama') { const un = await M.unloadOthers(ollamaBase(), m.model, { timeoutMs: 15000 }); return { unloaded: un } }
  if (m.provider.startsWith('peer:')) { const peer = peers.get(m.provider.slice(5)); if (peer) try { await peerFetch(cfg, peer.url + '/api/unload', { method: 'POST', body: { keep: m.model } }) } catch {} }
  return { unloaded: [] }
}
async function agentModelId(m) {        // Ollama defaults to a 4K context; the agent needs more, so use a larger-context copy (same weights)
  if (m.provider === 'ollama' && /^(ollama)$/.test(m.provider) && !/-aime:|^qwen-aime/.test(m.model)) {
    const mem = M.memInfo()
    const ctx = (mem.ramAvailGB || 0) < 12 ? 8192 : 16384
    return M.ensureCtxVariant(ollamaBase(), m.model, ctx)
  }
  if (m.provider.startsWith('peer:')) {
    const peer = peers.get(m.provider.slice(5)); if (!peer) return m.model
    try { const r = await peerFetch(cfg, peer.url + '/api/ctx-variant', { method: 'POST', body: { model: m.model } }); const j = await r.json(); return j.variant || m.model } catch { return m.model }
  }
  return m.model
}
const isActive = j => j.status === 'running' || j.status === 'pending'
const excludeMatcher = list => { const l = [...list].map(x => String(x).toLowerCase()).filter(Boolean); return name => l.some(x => String(name).toLowerCase().includes(x)) }
let sessionExclude = []        // from an "exclude X" message sent while no job was pending: applies to the next job
async function routeFor(task, conversational, excluded = excludeMatcher(cfg.router.exclude || [])) {
  const cls = M.classify(task, conversational), cands = (await M.candidates(cfg, router, peers)).filter(c => !excluded(c.model) && !excluded(`${c.provider}/${c.model}`))
  const d = M.choose(cands, cls, cfg.router)
  return { cls, cands, d }
}
const nodeOf = m => m.provider.startsWith('peer:') ? m.provider.slice(5) : cfg.nodeName
const waitDecision = (job, ms) => new Promise(res => { const t = setTimeout(() => job._decide?.('timeout'), ms); job._decide = v => { job._decide = null; clearTimeout(t); res(v) } })
const decide = (job, v) => job._decide ? (job.awaiting = null, job._decide(v), true) : false

async function cancelJob(job, why = 'stopped by user') {
  if (!isActive(job)) return false
  const was = job.status
  job.status = 'cancelled'; job.awaiting = null; markEnded(job); job.result = `Job cancelled (${why}).`
  emit(job, { type: 'route', text: `🛑 Job ${job.id.slice(0, 8)} cancelled: ${why}` })
  decide(job, 'cancel')
  try { job.ollamaAbort?.abort() } catch {}
  abortTracked()
  if (job.proc) { try { execFileSync('pkill', ['-TERM', '-P', String(job.proc.pid)]) } catch {} try { job.proc.kill('SIGTERM') } catch {} setTimeout(() => { try { job.proc.kill('SIGKILL') } catch {} }, 3000).unref() }
  if (job.remoteId) { const peer = peers.get(job.node); if (peer) try { await peerFetch(cfg, `${peer.url}/api/jobs/${job.remoteId}/stop`, { method: 'POST', timeout: 10000 }) } catch {} }
  const localModel = job.model?.model && !String(job.model?.provider || '').startsWith('peer:')
  if (localModel) await M.releaseModel(ollamaBase(), job.model.model)
  if (was === 'running' && ![...jobs.values()].some(j => j !== job && isActive(j))) await M.unloadOthers(ollamaBase(), '').catch(() => {})
  saveJob(job); return true
}

// Download a model into local Ollama. Only ever called after the user said go (job.consent).
async function pullModel(job, model) {
  if (job.consent !== true) throw new Error('refusing to download without the user\'s go-ahead')
  emit(job, { type: 'route', text: `⬇️ Downloading **${model}** (you approved this)…` })
  const r = await post(ollamaBase() + '/api/pull', {}, { model, stream: true })
  if (!r.ok) throw new Error(`ollama pull failed: HTTP ${r.status}`)
  let buf = '', lastPct = -10, ok = false
  for await (const c of r.stream) {
    if (job.status === 'cancelled') { r.stream.destroy(); throw new Error('cancelled') }
    buf += c; const lines = buf.split('\n'); buf = lines.pop()
    for (const l of lines) { let j; try { j = JSON.parse(l) } catch { continue }
      if (j.error) throw new Error(j.error)
      if (j.status === 'success') ok = true
      if (j.total && j.completed != null) { const pct = Math.floor(j.completed / j.total * 100); if (pct >= lastPct + 10) { lastPct = pct - (pct % 10); emit(job, { type: 'route', text: `⬇️ ${model}: ${pct}% (${(j.completed / 1e9).toFixed(1)} / ${(j.total / 1e9).toFixed(1)} GB)` }) } } }
  }
  if (!ok) throw new Error('download did not finish')
  emit(job, { type: 'route', text: `✅ **${model}** installed` }); return true
}

// Smallest installed local model that fits with 2 GB left for the desktop.
async function smallerInstalled(notModel) {
  const cands = await M.candidates(cfg, router, peers)
  const desktop = { ...(cfg.router || {}), marginGB: 2 }
  const ok = cands.filter(c => c.model !== notModel && !c.remote).map(c => ({ ...c, fit: M.fits(c, desktop) })).filter(c => c.fit.ok)
  ok.sort((a, b) => (a.sizeGB || 99) - (b.sizeGB || 99))
  return ok[0] || null
}

// The plan shown before every agent job: suggested downloads first, then the installed models that will run.
async function makePlan(job, project, task, routed, excluded, excl) {
  const lines = [`📋 **Model plan** for job ${job.id.slice(0, 8)}`]
  if (!routed) {
    const all = await router.allModels(); const chain = [project.model, ...project.fallbacks]
    const mem = M.memInfo(), loaded = await M.loadedModels(ollamaBase())
    const nodeMem = { ...mem, reclaimGB: loaded.reduce((a, m) => a + m.sizeGB, 0) }
    const desktop = { ...(cfg.router || {}), marginGB: 2 }
    lines[0] += ' — project override (auto-routing off)'
    const sized = chain.map(m => {
      const found = all.find(a => a.provider === m.provider && a.model === m.model)
      const sizeGB = found?.size ? found.size / 1e9 : 0
      const fit = sizeGB ? M.fits({ sizeGB, nodeMem }, desktop) : { ok: true, why: 'size unknown' }
      return { ...m, node: nodeOf(m), sizeGB, fit, installed: !!found }
    })
    sized.forEach((m, i) => lines.push(`${i + 1}. ${i ? '↩️ fallback' : 'primary'}: **${m.model}** on ${m.node}${m.provider.startsWith('peer:') ? ' (LAN peer)' : ''} — ${m.installed ? '✅ installed' : '⚠️ not found'} — ${m.fit.ok ? m.fit.why : '⚠️ ' + m.fit.why}`))
    const tight = sized.filter(m => m.installed && m.fit && !m.fit.ok)
    const ask = tight.length > 0
    const swap = M.swapInfo()
    const primary = sized.find(m => m.installed) || sized[0]
    const zramHint = M.zramHintFor({ sizeGB: primary?.sizeGB || 0, fitOk: primary ? primary.fit.ok : false, swap })
    if (zramHint) lines.push('💡 No zram or swap is on. A large model is more likely to be killed.')
    if (ask) lines.push(`⏸️ **${tight[0].model}** does not fit in free memory (${tight[0].fit.why}). Other models are unloaded first. Reply **go** after freeing memory. If it still does not fit, it will not load. **STOP** cancels.`)
    const askText = ask ? `⏸️ **${tight[0].model}** does not fit (${tight[0].fit.why}). Reply **go** after freeing memory. If it still does not fit, AIME will not load it and will name a smaller model. **STOP** cancels.` : ''
    const memory = tight.length ? { model: tight[0].model, sizeGB: tight[0].sizeGB, needGB: tight[0].fit.need, haveGB: +(nodeMem.ramAvailGB + (nodeMem.reclaimGB || 0)).toFixed(1) } : null
    return { chain: sized.map(m => ({ provider: m.provider, model: m.model, node: m.node })), suggestions: [], ask, askText, lines, zramHint, memory }
  }
  const { cls, cands, d } = routed
  lines[0] += ` — ${cls.type} task${cls.hard ? ' (hard)' : ''}`
  if (excl.length) lines.push(`🚫 Excluded for this job: ${excl.join(', ')}`)
  const cat = await catalog.refresh(cfg).catch(() => ({ online: false }))
  let suggestions = []
  if (cat.disabled) { /* check turned off in config */ }
  else if (!cat.online) lines.push('📴 offline: using installed models')
  else {
    const mem = M.memInfo(), loaded = await M.loadedModels(ollamaBase())
    const nodes = [{ node: cfg.nodeName, nodeMem: { ...mem, reclaimGB: loaded.reduce((a, m) => a + m.sizeGB, 0) }, maxParamsB: cfg.router.maxParamsB }, ...peers.list().map(p => ({ node: p.name, nodeMem: { ramAvailGB: p.ramAvailGB ?? 0, vramFreeGB: p.vramFreeGB ?? 0, reclaimGB: p.reclaimGB ?? 0 } }))]
    const all = catalog.suggest({ cls, installed: cands, nodes, cfg, excluded, bestStrength: Math.max(0, ...(d.ranked || []).map(c => c.strength)) })
    suggestions = all.filter(s => s.fits.some(f => f.ok)).slice(0, cfg.catalog?.maxSuggestions ?? 3)        // only worth listing if it fits on this machine or a peer
    const tooBig = all.filter(s => !s.fits.some(f => f.ok))
    const age = cat.fetchedAt ? `catalog refreshed ${Math.max(1, Math.round((Date.now() - cat.fetchedAt) / 3600e3))} h ago` : 'bundled catalog'
    if (suggestions.length) {
      lines.push(`⬇️ **Suggested downloads** — newer/better for this task, NOT installed (online; ${age}). Nothing downloads unless you say so:`)
      suggestions.forEach((s, i) => lines.push(`${i + 1}. **${s.model}** — would download ~${s.sizeGB} GB — ${s.reason} — fits: ${s.fits.map(f => `${f.node} ${f.ok ? '✅' : '❌'} (${f.why})`).join('; ')}`))
    } else lines.push(`✅ Checked for newer/better models (online; ${age}): nothing better that fits on ${nodes.length > 1 ? 'this machine or a peer' : 'this machine'}`)
    if (tooBig.length) lines.push(`ℹ️ ${tooBig.length} stronger model${tooBig.length > 1 ? 's' : ''} exist but fit on no machine here (e.g. ${tooBig[0].model}, ~${tooBig[0].sizeGB} GB), so I skipped ${tooBig.length > 1 ? 'them' : 'it'}`)
  }
  let chain = d.pick ? [d.pick, ...d.stronger.slice(0, 2)] : []
  if (d.pick && !d.stronger.length) { const fb = d.ranked.find(c => c !== d.pick && c.caps.tools && c.strength >= d.pick.strength * 0.7); if (fb) chain.push(fb) }
  chain = dedupeChain(chain.filter(Boolean))
  if (chain.length) {
    lines.push('✅ **Installed models I will use:**')
    chain.forEach((c, i) => lines.push(`${i + 1}. ${i ? '⬆️ escalation' : 'primary'}: **${c.model}** — installed, ${c.sizeGB ? c.sizeGB.toFixed(1) + ' GB' : 'size n/a'} — on ${c.node}${c.remote ? ' (LAN peer)' : ''} — ${i ? `stronger (strength ${c.strength}); only used if the previous model can't finish` : `${d.why}; ${c.fit?.why || ''}`}`))
  } else lines.push(`⚠️ No installed model fits in free memory right now${d.skipped?.length ? ' (' + d.skipped.map(s => `${s.c.model}: ${s.fit.why}`).join('; ') + ')' : ''}`)
  if (chain.length && d.skipped?.length) lines.push(`🧭 Skipped, won't fit in free memory: ${d.skipped.map(s => `${s.c.model} (${s.fit.why})`).join(', ')}`)
  const pullable = suggestions.filter(s => s.fits.find(f => f.node === cfg.nodeName)?.ok)
  const ask = pullable.length > 0 && (cfg.plan?.askOnSuggestions ?? true)
  const askText = ask ? `⏸️ Waiting for you. Reply **\`go\`** to run with the installed models${chain.length ? '' : ' (none fit right now)'}, **\`download ${suggestions.indexOf(pullable[0]) + 1}\`** (or \`download ok\`) to download ${pullable[0].model} (~${pullable[0].sizeGB} GB) first, \`exclude <model>\` to drop a model, or **STOP** to cancel.` : ''
  const swap = M.swapInfo()
  const lead = chain[0]
  const zramHint = M.zramHintFor({ sizeGB: lead?.sizeGB || (d.skipped?.[0]?.c.sizeGB || 0), fitOk: lead ? true : false, swap })
  if (zramHint) lines.push('💡 No zram or swap is on. A large model is more likely to be killed.')
  return { chain: chain.map(c => ({ provider: c.provider, model: c.model, node: c.node, strength: c.strength, paramsB: c.paramsB })), suggestions, ask, askText, lines, zramHint, memory: null }
}

function machineList() {
  const mem = M.memInfo(), swap = M.swapInfo()
  const hw = hardware || {}
  const gpu = hw.gpus?.[0] || {}
  const local = { name: cfg.nodeName, local: true, gpuKind: mem.gpuKind, vramFreeGB: mem.vramFreeGB, vramTotalGB: mem.vramTotalGB, gttFreeGB: mem.gttFreeGB, ramFreeGB: mem.ramAvailGB, swap, cpuThreads: hw.cpu?.threads || os.cpus().length, tokensPerSec: cachedTps(), load: loadAvg(), busy: running() > 0, reclaimGB: 0, gpuModel: gpu.model || '', powerLimitW: gpu.powerLimitW || 0, pcie: gpu.pcie || '', cpuTempC: hw.temps?.cpuC || 0, gpuTempC: hw.temps?.gpuC || 0, limits: hw.limits || null }
  const rest = peers.list().map(p => ({ name: p.name, local: false, gpuKind: p.gpuKind || 'none', vramFreeGB: p.vramFreeGB, vramTotalGB: p.vramTotalGB, gttFreeGB: p.gttFreeGB, ramFreeGB: p.ramAvailGB, swap: p.swap, cpuThreads: p.cpuThreads, tokensPerSec: p.tokensPerSec, load: p.load, busy: !!p.busy, reclaimGB: p.reclaimGB, limits: p.limits || p.hardware?.limits || null, powerLimitW: p.powerLimitW || 0, gpuTempC: p.gpuTempC || 0, cpuTempC: p.cpuTempC || 0, gpuModel: p.gpuModel || '' }))
  return [local, ...rest]
}
// 2.0.3: the sandbox bridge rejects '%' (except %20), so ':' in "peer:Name" stays raw.
const llmErr = new Map()   // 2.0.3: project -> { count, last } model endpoint errors during the current agent run
const urlSeg = s => encodeURIComponent(String(s)).replace(/%3A/gi, ':')
// 2.0.3: files the agent changed on disk (bash heredocs count too), so "TASK COMPLETE" with nothing written is refused.
function snapshotDir(dir) {
  const seen = new Map(); let n = 0
  const walk = (d, depth) => {
    if (depth > 5 || n > 5000) return
    let list = []
    try { list = fs.readdirSync(d, { withFileTypes: true }) } catch { return }
    for (const e of list) {
      if (['.aime', '.git', 'node_modules', '__pycache__', '.venv'].includes(e.name)) continue
      const p = path.join(d, e.name)
      if (e.isDirectory()) walk(p, depth + 1)
      else if (e.isFile()) { try { const st = fs.statSync(p); seen.set(p, st.mtimeMs + ':' + st.size); n++ } catch { /* gone */ } }
    }
  }
  walk(dir, 0)
  return seen
}
function changedFiles(dir, before) {
  if (!before) return []
  const out = []
  for (const [p, sig] of snapshotDir(dir)) if (before.get(p) !== sig) out.push(p)
  return out
}
function dirChanged(dir, before) {
  if (!before) return false
  const now = snapshotDir(dir)
  for (const [p, sig] of now) if (before.get(p) !== sig) return true
  return false
}
// 2.0.3: a model already in Ollama's memory (/api/ps) is never refused or re-checked: its RAM is already in use by itself.
function residentIn(loaded, model) {
  const bare = String(model || '').split('/').pop(); const [base, tag = 'latest'] = bare.split(':')
  return (loaded || []).some(x => x.name === bare || x.name === `${bare}:latest` || x.name === `${base}-aime:${tag}` || x.name.replace(/-aime(?=:)/, '') === bare)
}
async function isResident(model) { return residentIn(await M.loadedModels(ollamaBase()), model) }
async function admitLocalModel(modelName) {
  const bare = String(modelName || '').split('/').pop()
  if (await isResident(bare)) return { ok: true, resident: true }
  const tags = await router.localModels().catch(() => [])
  const found = tags.find(m => m.model === bare)
  const decision = M.loadDecision({ model: bare, sizeGB: found?.size ? found.size / 1e9 : 0, paramsB: M.paramsB(found || { model: bare }), mem: M.memInfo(), loaded: await M.loadedModels(ollamaBase()), swap: M.swapInfo(), limits: hardware?.limits || null })
  if (!decision.ok) return { ok: false, status: 409, error: `Refusing to load ${bare}: ${decision.why}` }
  if (decision.unload.length) await M.unloadOthers(ollamaBase(), bare)
  return { ok: true }
}
function bindAbort(req, res) {
  const ctrl = trackAbort()
  req.on('close', () => { if (!res.writableEnded) ctrl.abort() })
  const job = [...jobs.values()].find(j => j.status === 'running')
  if (job) job.ollamaAbort = ctrl
  return ctrl
}
async function runLightStep(step, taskText) {
  const prompt = `${step.label}. ${String(taskText || '').slice(0, 800)}`
  const body = { model: 'ollama/llama3.2:3b', messages: [{ role: 'user', content: prompt }], stream: false, max_tokens: 160 }   // 2.0.3: short answer so CPU-only peers finish
  if (!step.node || step.node === cfg.nodeName) {
    const gate = await admitLocalModel('llama3.2:3b')
    if (!gate.ok) return gate.error
    await post(ollamaBase() + '/v1/chat/completions', {}, body).catch(() => {})
    return ''
  }
  const peer = peers.get(step.node)
  if (!peer) return 'peer offline'
  try {
    await peerFetch(cfg, peer.url + '/v1/chat/completions', { method: 'POST', body, timeout: LIGHT_PEER_TIMEOUT_MS })
    return ''
  } catch {
    const fb = fallbackToLocal(step, machineList())
    const gate = await admitLocalModel('llama3.2:3b')
    if (!gate.ok) return `peer timed out; ${gate.error}`
    await post(ollamaBase() + '/v1/chat/completions', {}, body).catch(() => {})
    return `peer timed out; ran on ${fb.node}`
  }
}
async function finishLight(job, step, task) {
  if (step.kind === 'test' || /test|lint|verif/i.test(step.label || '')) {   // 2.0.3: a test step reports AIME's real verification, it does not ask a model
    if (job.verified) job.doneSteps = [...new Set([...(job.doneSteps || []), step.label])]
    emit(job, { type: 'route', text: `${step.label}: ${job.verified ? 'passed (AIME ran the program and checked the output)' : 'not counted (no verified program run)'}` })
    return
  }
  const note = await runLightStep(step, task)
  const failed = /timed out|does not fit|failed|unreachable/i.test(note || '')
  if (!failed) job.doneSteps = [...new Set([...(job.doneSteps || []), step.label])]
  emit(job, { type: 'route', text: note ? `${step.label}: ${note}` : `${step.label} on ${step.node}` })
}

async function startJob({ project: name, task, model, runOn, repo, exclude = [], clientId, balance, steps, assignment, readOnly } = {}) {
  const prior = existingClientJob(jobs.values(), clientId)
  if (prior) return prior
  if (/[{}]/.test(String(name || ''))) return { id: crypto.randomUUID(), status: 'error', result: 'A project name cannot contain { or } (that looks like an unfilled placeholder).', events: [] }
  const dir = projectDir(name)
  if (!fs.existsSync(dir)) {
    if (repo) {
      execFileSync('git', ['clone', '--', safeRepoUrl(repo), dir])
      fs.rmSync(path.join(dir, '.aime'), { recursive: true, force: true })
    } else initProject(dir, asModel(model, cfg.defaultModel) || cfg.defaultModel)
  }
  const project = loadProject(dir, cfg)
  const explicit = model ? asModel(model, null) : null
  project.model = asModel(explicit || project.model, cfg.defaultModel) || { provider: 'auto', model: 'auto' }
  if (runOn) project.runOn = runOn
  // a model hosted on this node may arrive as "peer:<me>" after a hand-off
  const self = m => m && m.provider === `peer:${cfg.nodeName}` ? { ...m, provider: 'ollama' } : m
  project.model = self(project.model); project.fallbacks = (project.fallbacks || []).map(f => self(asModel(f, null))).filter(Boolean)
  const excl = [...new Set([...(cfg.router.exclude || []), ...(project.exclude || []), ...exclude, ...sessionExclude])]; sessionExclude = []
  const excluded = excludeMatcher(excl)
  const job = { id: randomUUID(), project: name, task, model: project.model, node: cfg.nodeName, status: 'pending', events: [], started: Date.now(), exclude: excl, clientId: clientId || null, steps: Array.isArray(steps) ? steps : null, assignment: assignment || '', readOnly: readOnlyJob(name, readOnly) }
  jobs.set(job.id, job)
  saveJob(job)
  let routed = null
  if (project.auto && !explicit) routed = await routeFor(task, false, excluded)
  const target = routed && ['auto', 'local'].includes(project.runOn) ? null : pickNode(project)
  if (target && target !== cfg.nodeName) {             // hand off to a peer (it shows its own plan and pause; we mirror its events)
    const peer = peers.get(target)
    if (!peer) return failJob(job, `peer ${target} offline`)
    job.node = target
    const sent = (project.auto && !explicit) ? undefined : handoffModel(project.model, cfg.nodeName)
    let remote
    try {
      const r = await peerFetch(cfg, peer.url + '/api/jobs', { method: 'POST', timeout: 30000, body: { project: name, task, model: sent, runOn: 'local', repo, exclude: excl, clientId: job.id, balance: false } })
      remote = r.ok ? await r.json() : null
    } catch { remote = null }
    if (!remote?.id) {
      try { await peerFetch(cfg, `${peer.url}/api/jobs/client/${job.id}/stop`, { method: 'POST', timeout: 10000 }) } catch {}
      return failJob(job, `peer ${target} did not accept the job`)
    }
    job.remoteId = remote.id
    const poll = setInterval(async () => {
      try {
        const r = await peerFetch(cfg, `${peer.url}/api/jobs/${remote.id}`)
        if (!r.ok) { failJob(job, `peer ${target} lost the job`); clearInterval(poll); return }
        const s = await r.json()
        for (const ev of (s.events || []).slice(job.events.length)) emit(job, ev); job.awaiting = s.awaiting || null; if (s.model) job.model = s.model
        if (job.status !== 'cancelled') job.status = s.status
        if (!['running', 'pending'].includes(s.status)) { job.result = s.result; clearInterval(poll) }
      } catch {}
    }, 2000)
    return job
  }

  let plan
  try { plan = await makePlan(job, project, task, routed, excluded, excl) }
  catch (e) { return failJob(job, e.message || String(e)) }
  const balancing = balance !== false && cfg.balance?.enabled !== false && peers.list().length >= 1 && (!project.runOn || project.runOn === 'auto')
  const balancePlan = balancing ? planWork(task, machineList()) : null
  if (balancePlan) {
    job.steps = balancePlan.steps
    job.assignment = balancePlan.assignment
    const code = balancePlan.steps.find(s => s.kind === 'code') || balancePlan.steps.find(s => s.weight === 'heavy')
    if (code && plan.chain[0]) {
      plan.chain = M.primaryForCodeStep(plan.chain, code.node, cfg.nodeName, routed?.cands || [])
      plan.lines = M.retargetPrimaryLine(plan.lines, plan.chain[0])
    }
    plan.lines.push('**Machines**')
    for (const line of balancePlan.lines) plan.lines.push(line)
    if (!plan.ask) { plan.ask = true; plan.askText = '⏸️ Machine plan is above. Reply **go** to run it, or **STOP** to cancel.' }
  }
  job.zramHint = !!plan.zramHint
  job.memory = plan.memory || null
  for (const l of plan.lines) emit(job, { type: 'route', text: l })
  const canPull = pl => pl.suggestions.some(s => s.fits.find(f => f.node === cfg.nodeName)?.ok)
  if (!plan.chain.length && !canPull(plan)) {
    const alt = await smallerInstalled(null)
    return failJob(job, 'No installed model fits in the free memory right now. Close some apps (or unload models) and try again.' + (alt ? ` A smaller model that fits is **${alt.model}**.` : ''))
  }
  if (plan.chain[0]) job.model = { provider: plan.chain[0].provider, model: plan.chain[0].model }
  ;(async () => {
    try {
    // ----- gate: the user sees the plan first and can STOP / exclude / approve a download -----
    const delay = cfg.plan?.delaySec ?? 10
    let ask = plan.ask
    for (;;) {
      if (ask) {
        job.awaiting = { kind: 'choice', suggestions: plan.suggestions.map(s => s.model) }
        emit(job, { type: 'route', text: plan.askText })
        const v = await waitDecision(job, (cfg.plan?.consentTimeoutMin ?? 30) * 60e3)
        job.awaiting = null
        if (v === 'cancel' || job.status === 'cancelled') return
        if (v === 'timeout') { job.status = 'cancelled'; job.result = 'Cancelled: no reply to the model plan.'; return }
        if (v?.model) {
          const picked = chooseGoModel(plan.chain, v.model, cfg.nodeName)
          const sug = plan.suggestions.find(s => s.model === picked.model?.model)
          if (sug) {
            if (!sug.fits.find(f => f.node === cfg.nodeName)?.ok) { emit(job, { type: 'warn', text: `${sug.model} does not fit on ${cfg.nodeName}. Reply go to use an installed model, or STOP.` }); continue }
            job.consent = true
            try { await pullModel(job, sug.model) } catch (e) { if (job.status === 'cancelled') return; emit(job, { type: 'warn', text: `download failed: ${e.message}; continuing with ${picked.model.model}` }) }
            job.consent = false
          }
          plan.chain = picked.chain
          job.model = picked.model
          emit(job, { type: 'route', text: `Using **${job.model.provider}/${job.model.model}** because you picked it.` })
          break
        }
        if (v?.download) {
          const s = typeof v.download === 'number' ? plan.suggestions[v.download - 1] : plan.suggestions.find(x => x.model.includes(v.download)) || plan.suggestions[0]
          if (!s || !s.fits.find(f => f.node === cfg.nodeName)?.ok) { emit(job, { type: 'warn', text: s ? `${s.model} does not fit on ${cfg.nodeName}; run it on a peer (\`ollama pull ${s.model}\` there) or reply \`go\`` : 'no such suggestion' }); continue }
          job.consent = true
          try { await pullModel(job, s.model) } catch (e) { if (job.status === 'cancelled') return; emit(job, { type: 'warn', text: `download failed: ${e.message}; continuing with installed models` }) }
          job.consent = false
          routed = await routeFor(task, false, excluded); plan = await makePlan(job, project, task, routed, excluded, excl)
          job.zramHint = !!plan.zramHint
          job.memory = plan.memory || null
          for (const l of plan.lines) emit(job, { type: 'route', text: l })
          ask = false; continue
        }
        break                                             // 'go'
      }
      emit(job, { type: 'route', text: `⏳ Starting in ${delay}s with the models above. Reply **STOP** to cancel (or press Stop), or \`exclude <model>\` to drop one.` })
      const v = await waitDecision(job, delay * 1000)
      if (v === 'cancel' || job.status === 'cancelled') return
      if (v?.model) {
        const picked = chooseGoModel(plan.chain, v.model, cfg.nodeName)
        plan.chain = picked.chain
        job.model = picked.model
        emit(job, { type: 'route', text: `Using **${job.model.provider}/${job.model.model}** because you picked it.` })
      }
      break
    }
    if (!plan.chain.length) { failJob(job, 'No installed model fits in the free memory right now.'); return }
    if (plan.memory) {
      const unloaded = await M.unloadOthers(ollamaBase(), '').catch(() => [])
      if (unloaded.length) emit(job, { type: 'route', text: `🧹 Unloaded ${unloaded.join(', ')} before loading ${plan.memory.model}` })
      const memNow = M.memInfo(), loadedNow = await M.loadedModels(ollamaBase())
      const nodeMem = { ...memNow, reclaimGB: loadedNow.reduce((a, m) => a + m.sizeGB, 0) }
      const fit = M.fits({ sizeGB: plan.memory.sizeGB, nodeMem }, { ...(cfg.router || {}), marginGB: 2 })
      if (!fit.ok) {
        const alt = await smallerInstalled(plan.memory.model)
        failJob(job, `**${plan.memory.model}** still does not fit (${fit.why}).` + (alt ? ` A smaller model that fits is **${alt.model}**.` : ' No smaller installed model fits either.'))
        return
      }
    }
    job.model = { provider: plan.chain[0].provider, model: plan.chain[0].model }
    const chain = plan.chain
    try { execFileSync('/usr/bin/sudo', ['-k'], { timeout: 3000, stdio: 'ignore' }) } catch {}   // drop any cached sudo credential before an agent runs
    if (thermalPause) emit(job, { type: 'warn', text: 'GPU or CPU stayed hot for more than 10 seconds. Extra steps stay paused and only one model runs.' })
    job.status = 'running'; emit(job, { type: 'route', text: '▶️ Starting the job…' })
    let attempt = task, best = null
    const diskBefore = snapshotDir(dir)
    for (let i = 0; i < chain.length; i++) {
      let m = chain[i]
      try {
        if (routed) {                            // re-check memory right before loading, then unload the previous model
          if (i > 0) {
            const fresh = (await M.candidates(cfg, router, peers)).find(c => c.provider === m.provider && c.model === m.model)
            const f = fresh && M.fits(fresh, cfg.router)
            if (f && !f.ok && !(await isResident(m.model))) { emit(job, { type: 'route', text: `🧭 Skipping **${m.model}**: ${f.why}` }); continue }
            emit(job, { type: 'route', text: `⬆️ Escalating to **${m.model}** on ${m.node} (stronger, strength ${m.strength}) because the previous model did not finish${best ? ' correctly' : ''}` })
            attempt = task + '\n\nNote: an earlier attempt in this folder may have created or changed files but did not finish. Inspect the current files, fix any problems, run the tests, and finish.'
          }
          const { unloaded } = await prepareLocal(m)
          if (unloaded.length) emit(job, { type: 'route', text: `🧹 Unloaded ${unloaded.join(', ')} to make room` })
        }
        job.model = { provider: m.provider, model: m.model }
        if (!String(m.provider).startsWith('peer:')) {      // 2.0.3: not enough memory here -> send the model to a peer that has it
          const gate = await admitLocalModel(m.model).catch(() => ({ ok: true }))
          if (!gate.ok) {
            const alt = peers.list().find(p => (p.models || []).some(x => x.model === m.model))
            if (alt) {
              emit(job, { type: 'route', text: `🧭 ${gate.error}. Sending **${m.model}** to ${alt.name} instead.` })
              m = { ...m, provider: 'peer:' + alt.name, node: alt.name }
              job.model = { provider: m.provider, model: m.model }
            }
          }
        }
        const ep = router.endpoint(m.provider, project.providers)
        let useId = m.model
        try { useId = await agentModelId(m) } catch (e) { emit(job, { type: 'warn', text: `Could not start ${m.model} (${e.message}). Using the installed tag.` }) }
        const modelId = ep.viaPeer ? `ollama/${useId}` : useId
        const pb = m.paramsB ?? parseFloat((String(m.model).match(/(\d+(?:\.\d+)?)\s*b\b/i) || [])[1]) ?? NaN
        if (pb <= SMALL_MODEL_B) emit(job, { type: 'warn', text: `⚠️ ${m.model} is a small model (4B or less). Results may be shallow: check them, or pick a bigger model.` })
        const noSub = true      // 2.0.3: local models never get dsh's multi-agent tools (spawn/wait_agent/send_message loop for minutes)
        const admin = job.readOnly === true || isAdminTask(task)
        if (!jobTokens.has(job.id)) jobTokens.set(job.id, newJobToken())
        const llmErrors = { count: 0, last: '' }; llmErr.set(name, llmErrors)
        const dopts = { llmErrors, permissionMode: admin ? 'read-only' : undefined, admin, jobId: job.id, jobToken: jobTokens.get(job.id), onChild: p => { job.proc = p } }
        if (admin) emit(job, { type: 'route', text: '🔒 System task: read-only mode, no sudo/pkexec, no password prompts' })
        const patch = writePatch(project, { baseURL: `http://127.0.0.1:${cfg.listen.port}/llm/${urlSeg(name)}/${urlSeg(m.provider)}/v1`, providerId: m.provider }, modelId, { noSubagents: noSub })
        job.events.push({ type: 'info', text: `running dsh with ${m.provider}/${m.model} in ${dir}` })
        const files = job.files ||= new Map(); let texts = 0
        const onEv = ev => {
          emit(job, ev)
          if (ev.type === 'tool_call') job.toolCalls = (job.toolCalls || 0) + 1
          if (ev.type === 'tool_call' && /^(bash|shell|pwsh)$/.test(ev.tool || '')) { job._cmds ||= new Map(); if (ev.callId) job._cmds.set(ev.callId, ev.input?.command || '') }
          if (ev.type === 'tool_result' && job._cmds?.has(ev.callId)) {
            const command = job._cmds.get(ev.callId)
            const res = String(ev.result || '')
            const code = res.match(/\[exit code:\s*(-?\d+)\]/i)
            const ok = ev.status !== 'error' && (!code || code[1] === '0') && !/\bFAILED\b|Traceback|SyntaxError/.test(res)
            job.testRuns = job.testRuns || []
            job.testRuns.push({ command, ok, netErr: !ok && isNetworkError(res) })
          }
          if (ev.type === 'tool_call' && /^(write|edit|multiedit|apply_patch|patch)$/.test(ev.tool || '')) { const f = ev.input?.file_path || ev.input?.path; if (f) files.set(f, ev.tool === 'write' ? 'written' : 'edited') }
          if (ev.type === 'text' && ev.text?.trim()) { job.lastText = ev.text; texts++ }
        }
        let out = await runDsh(cfg, project, patch, attempt, onEv, {}, null, dopts)
        if (job.status === 'cancelled') return
        if (out.code !== 0 && /will not run the agent/.test(out.final || '')) {
          job.status = 'error'
          job.result = out.final
          return
        }
        // nudge only when the agent was actually working (made tool calls) and then stopped without TASK COMPLETE.
        // A reply with no tool calls is a finished answer, not a stall.
        for (let round = 1; out.code === 0 && !isComplete(out.final) && out.toolCalls > 0 && out.sessionId && round <= (cfg.dsh.maxContinues ?? 3); round++) {
          emit(job, { type: 'info', text: `agent stopped without TASK COMPLETE - continuing (${round}/${cfg.dsh.maxContinues ?? 3})` })
          out = await runDsh(cfg, project, patch, CONTINUE_PROMPT, onEv, {}, out.sessionId, dopts)
          if (job.status === 'cancelled') return
        }
        if (out.code === 0) {
          const clean = t => (t || '').replace(/\s*TASK COMPLETE\W*$/i, '').trim()
          if (unparsedToolCall(out.final) && out.sessionId) {
            emit(job, { type: 'warn', text: 'The model returned a tool call that did not run. Asking it once more without sandbox_permissions.' })
            out = await runDsh(cfg, project, patch, 'Your previous reply was a tool call that did not run. Call the tool again and do not set sandbox_permissions.', onEv, {}, out.sessionId, dopts)
            if (job.status === 'cancelled') return
          }
          if (unparsedToolCall(out.final)) {
            failJob(job, 'The model returned a tool call that did not run.')
            return
          }
          if (expectsWrittenFile(task) && files.size === 0 && !dirChanged(dir, diskBefore) && out.sessionId) {
            emit(job, { type: 'warn', text: 'The model finished without writing a file. Asking it to try again.' })
            out = await runDsh(cfg, project, patch, 'You have not written any file. Use the write tool now, then end with TASK COMPLETE.', onEv, {}, out.sessionId, dopts)
            if (job.status === 'cancelled') return
          }
          if (expectsWrittenFile(task) && files.size === 0 && !dirChanged(dir, diskBefore)) {
            failJob(job, 'The model finished without writing any files. Nothing was saved. Try again or pick another model.')
            return
          }
          const asked = requestedTests(task)
          if (asked.length) {
            const existing = asked.filter(name => fs.existsSync(path.join(dir, name)) || fs.existsSync(path.join(dir, path.basename(name))))
            const missing = missingRequestedTests(asked, job.testRuns || [], existing)
            if (missing.length) {
              const note = `Not done. These requested tests did not both exist and run: ${missing.join(', ')}.`
              if (routed && i < chain.length - 1) { emit(job, { type: 'warn', text: note }); continue }
              failJob(job, note)
              return
            }
            job.doneSteps = [...new Set([...(job.doneSteps || []), ...asked.map(name => `Ran ${name}`)])]
          }
          if (expectsWrittenFile(task)) {                // 2.0.3: AIME verifies the work itself (real data, valid config, program actually ran)
            const changedNow = () => [...new Set([...realFileChanges(job).map(([f]) => f), ...changedFiles(dir, diskBefore)])]
            const review = () => { const ch = changedNow(); const pr = checkProject({ dir, task, files: ch }); const rs = runStatus(job.testRuns || [], ch); if (rs === 'network') { if (!job._noNetWarned) { job._noNetWarned = true; emit(job, { type: 'warn', text: '🌐 ' + NO_NET_NOTE }) } } else if (rs === 'none' && ch.some(f => CODE_FILE.test(f))) pr.push('The program was never run, so nothing proves it works.'); return pr }
            let problems = review()
            if (problems.length && out.sessionId && !job._verifyRound) {
              job._verifyRound = true
              emit(job, { type: 'warn', text: '🔎 AIME check failed: ' + problems.join(' ') })
              out = await runDsh(cfg, project, patch, 'AIME checked your work and it is NOT done:\n- ' + problems.join('\n- ') + '\nFix these now: fetch real data instead of hardcoding it, use valid config syntax, run the program with bash and show its real output, then end with TASK COMPLETE.', onEv, {}, out.sessionId, dopts)
              if (job.status === 'cancelled') return
              problems = review()
            }
            if (problems.length) {
              const note = 'Not done. AIME verification failed: ' + problems.join(' ')
              if (routed && i < chain.length - 1) { emit(job, { type: 'warn', text: note }); continue }
              failJob(job, note)
              return
            }
            job.verified = true
            job.doneSteps = [...new Set([...(job.doneSteps || []), job._noNetWarned ? 'Checked: no stubs found; live data not verified (no network in check)' : 'Verified: program ran and output checked'])]
          }
          const complete = isComplete(out.final) || !out.toolCalls
          best = { result: clean(out.final) || clean(job.lastText) || '', complete }
          if (out.toolCalls) job.doneSteps = [...new Set([...(job.doneSteps || []), 'Code'])]
          if (!complete && routed && i < chain.length - 1) continue        // escalate to a stronger model
          break
        }
        job.result = out.final
        if (i === chain.length - 1 && !job._fellBack) {   // 2.0.3: "trying next model" really runs a fallback
          job._fellBack = true
          const peer = peers.list().find(p => p.name !== m.node && (p.models || []).some(x => x.model === m.model))
          const alt = peer ? { provider: 'peer:' + peer.name, model: m.model, node: peer.name } : await smallerInstalled(m.model).then(s => s && { provider: 'ollama', model: s.model, node: cfg.nodeName }).catch(() => null)
          if (alt) { chain.push({ ...m, ...alt }); emit(job, { type: 'route', text: `exit ${out.code}: falling back to **${alt.model}** on ${alt.node}` }); continue }
        }
        job.events.push({ type: 'warn', text: `exit ${out.code}, ${i < chain.length - 1 ? 'trying next model' : 'no fallback model left'}` })
      } catch (e) { if (job.status === 'cancelled') return; job.events.push({ type: 'error', text: e.message }) }
    }
    if (job.status === 'cancelled') return
    if (best) {
      const lights = (job.steps || []).filter(s => s.weight === 'light')
      if (thermalPause) emit(job, { type: 'warn', text: 'New steps are paused until the CPU and GPU cool down.' })
      else if (thermalParallel === 1) {
        for (const s of lights) await finishLight(job, s, task)
      } else {
        await Promise.all(lights.map(s => finishLight(job, s, task)))
      }
      job.status = 'done'; job.complete = best.complete; markEnded(job); job.result = summaryWithSteps(best.result, job.doneSteps)
      writeJobLog(job)
    } else failJob(job, job.result || 'The job failed before it recorded a result.')
    } catch (e) {
      if (job.status !== 'cancelled') failJob(job, e.message || String(e))
    }
  })()
  return job
}

// ---------- root requests: AIME never runs anything as root ----------
// Agents that need root only FILE a request here (via the sudo/pkexec shim). The daemon never executes it. The desktop app shows the
// exact command; if the user approves, the APP (not the daemon, not the agent) runs it through an interactive pkexec prompt.
const rootRequests = new Map()
function addRootRequest({ job: jobId, tool, argv }) {
  const j = jobs.get(jobId); const command = [tool, ...(Array.isArray(argv) ? argv : [])].map(String).join(' ').slice(0, 500)
  if ([...rootRequests.values()].some(r => r.job === jobId && r.command === command && r.status === 'pending')) return null
  if ([...rootRequests.values()].filter(r => r.job === jobId && r.status === 'pending').length >= 5) return null
  const r = { id: randomUUID().slice(0, 8), job: jobId || null, project: j?.project, tool: String(tool), argv: (Array.isArray(argv) ? argv : []).map(String).slice(0, 50), command, status: 'pending', requested: Date.now() }
  rootRequests.set(r.id, r)
  if (j) emit(j, { type: 'route', text: `🔐 The agent asked for root: \`${command}\` — NOT run. It is in the queue. AIME will not ask for your password until you open it.` })
  return r
}
function expireRootRequests(now = Date.now()) {
  const { expired } = splitRootRequests([...rootRequests.values()], now)
  for (const r of expired) {
    r.status = 'expired'
    r.finished = now
    try {
      appendAudit(DATA_DIR, {
        source: 'agent', feature: `Agent job ${String(r.job || 'unknown').slice(0, 8)}`, action: r.command,
        why: 'The request expired before you opened the queue.', outcome: 'expired', when: now,
      })
    } catch { /* the queue still expires */ }
  }
}

// ---------- HTTP ----------
const send = (res, code, obj) => { res.writeHead(code, { 'content-type': 'application/json', 'cache-control': 'no-store', 'x-content-type-options': 'nosniff' }); res.end(JSON.stringify(obj)) }
const body = req => readJsonBody(req, { maxBytes: +(process.env.AIME_MAX_BODY || 2_000_000), timeoutMs: +(process.env.AIME_BODY_TIMEOUT_MS || 15_000) })
function bearerOk(header, key) {
  const got = Buffer.from(String(header || ''))
  const want = Buffer.from(`Bearer ${key}`)
  if (got.length !== want.length) return false
  return timingSafeEqual(got, want)
}
// The browser page at / receives an HttpOnly cookie. It counts only on a same-origin
// fetch, so another local process still needs the bearer token.
const browserCookie = req => req.headers['sec-fetch-site'] === 'same-origin' && tokenEquals(cookieValue(req.headers.cookie, 'aime_session'), sessionToken())
const authed = req => req.aimeUnix === true || bearerMatches(req.headers.authorization, sessionToken()) || bearerMatches(req.headers['x-aime-token'] ? `Bearer ${req.headers['x-aime-token']}` : '', sessionToken()) || browserCookie(req)

async function v1Models() {
  const all = await router.allModels()
  const data = all.map(m => ({ id: `${m.provider}/${m.model}`, object: 'model', owned_by: m.peer ? `aime@${m.peer}` : `aime@${cfg.nodeName}` }))
  for (const p of listProjects()) if (p.name !== 'scratch') data.unshift({ id: `aime-agent/${p.name}`, object: 'model', owned_by: `aime@${cfg.nodeName}` })
  data.unshift({ id: 'aime-agent/scratch', object: 'model', owned_by: `aime@${cfg.nodeName}` })
  data.unshift({ id: 'aime-agent/auto', object: 'model', owned_by: `aime@${cfg.nodeName}` })   // default: router picks the model per task
  return { object: 'list', data }
}

function realFileChanges(job) {
  if (!job.files?.size) return []
  let dir = ''
  try { dir = projectDir(job.project) } catch { return [] }
  const since = (job.started || 0) - 2000
  return [...job.files].filter(([f]) => {
    try { const p = path.isAbsolute(f) ? f : path.join(dir, f); return fs.statSync(p).mtimeMs >= since } catch { return false }
  })
}
// 2.0.3: the job a chat reply answers (the last assistant message names it)
function jobFromHistory(messages) {
  const lastA = [...(messages || [])].reverse().find(m => m.role === 'assistant')
  const text = typeof lastA?.content === 'string' ? lastA.content : (lastA?.content || []).map(c => c.text || '').join('\n')
  const ids = [...String(text || '').matchAll(/\b[Jj]ob(?: ID:)?\s*\**\s*([0-9a-f]{8})\b/g)].map(x => x[1])
  for (const id of ids.reverse()) { const j = [...jobs.values()].find(x => x.id.startsWith(id)); if (j) return j }
  return null
}
const SMALLTALK = /^\s*(thanks|thank you|thx|ok(ay)?|great|cool|nice|got it|perfect|awesome|good job|nice work)\b[\s.!]*$/i
function agentSummary(job) {
  if (job.status === 'cancelled') return `🛑 ${job.result || 'Job cancelled.'}\n\n_Job ID: ${job.id.slice(0, 8)}_`
  let t = job.result && /\*\*Steps finished\*\*/.test(job.result) ? tidySummary(job.result) : summaryWithSteps(job.result || '', job.status === 'done' ? job.doneSteps : [])
  if (!t.trim()) t = job.status === 'done' ? (job.toolCalls ? 'The agent finished its work but did not write a closing message.' : 'The agent had no reply.') : `The job ${job.status === 'error' ? 'failed' : job.status}. ${job.events.filter(e => e.type === 'error' || e.type === 'warn').map(e => e.text).slice(-2).join(' ')}`
  const real = realFileChanges(job)                       // 2.0.3: only files that exist and changed during this job
  if (real.length) t += `\n\n**Files created or changed** (in ~/AIME-Projects/${job.project}):\n` + real.map(([f, a]) => `- \`${f}\` (${a})`).join('\n')
  else if (job.files?.size) t += '\n\n_No project file actually changed in this job._'
  if (job.toolCalls && !job.complete) t += '\n\n_Note: the agent stopped before confirming it was finished; check the result or ask it to continue._'
  return t + `\n\n_Job ID: ${job.id.slice(0, 8)} (saved: send \`status ${job.id.slice(0, 8)}\` any time, or open the AIME GUI > Jobs)_`
}

function voiceSystem(now = new Date()) {
  return CHAT_SYSTEM + ' VOICE MODE: your reply is spoken aloud by text-to-speech. Answer the question directly in one to three short conversational sentences. ' +
    'Plain words only: no markdown, lists, code, links, file paths, logs or emoji. Do not repeat the question or describe your tools or models. ' +
    `Your name is pronounced "Amy". The current local date and time is ${now.toLocaleString('en-US', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric', hour: 'numeric', minute: '2-digit' })}.`
}

// Open WebUI -> "aime-agent/<project>" runs a full dsh agent job and returns its final answer as a chat completion.
async function agentCompletion(b, res) {
  const name = (b.model.split('/')[1] || 'scratch').replace(/^auto$/, 'scratch')
  const last = [...(b.messages || [])].reverse().find(m => m.role === 'user')
  const task = typeof last?.content === 'string' ? last.content : (last?.content || []).map(c => c.text || '').join('\n')
  // ----- chat commands: STOP / go / download / exclude (apply to the newest pending or running job) -----
  const t1 = task.trim(), latest = pred => [...jobs.values()].filter(pred).sort((a, c) => c.started - a.started)[0]
  const stopM = t1.match(/^\/?(stop|abort|cancel)\b(?:\s+(?:job\s+)?([0-9a-f]{6,36}))?\s*[.!]*$/i)
  if (stopM) {
    const j = stopM[2] ? [...jobs.values()].find(x => x.id.startsWith(stopM[2].toLowerCase())) : latest(isActive)
    if (!j || !isActive(j)) return replyText(b, res, 'Nothing is running or pending, so there is nothing to stop.')
    await cancelJob(j, 'stopped by you'); return replyText(b, res, `🛑 Stopped job **${j.id.slice(0, 8)}**. Any loaded model has been unloaded.`)
  }
  const waiting = latest(j => j.status === 'pending')
  const dlM = t1.match(/^\/?(?:go\s+)?(?:download|pull)(?:\s+(?:ok|yes|it|now))?(?:\s+(\d+|[\w.:\/-]+))?\s*[.!]*$/i)
  const choice = dlM ? null : goRequest(t1)
  // A spoken turn never approves a plan, a download or a change of models: the microphone also hears videos and other people.
  // There is no setting that turns this off.
  const spoken = b.aime_voice === true
  if (spoken && waiting && (choice || dlM)) return replyText(b, res, 'There is a plan waiting for you. I do not approve it by voice. Type go, or use the button.')
  if (waiting && (choice || dlM)) {
    const dl = dlM ? (dlM[1] && /^\d+$/.test(dlM[1]) ? +dlM[1] : dlM[1] && !/^(ok|yes|it|now)$/i.test(dlM[1]) ? dlM[1] : 1) : null
    if (choice?.model) {
      const picked = chooseGoModel([waiting.model].filter(m => m?.model), choice.model, cfg.nodeName)
      if (picked.model) waiting.model = picked.model
    }
    const decision = dl ? { download: dl } : (choice?.model ? { model: choice.model } : 'go')
    if (waiting.remoteId) { const peer = peers.get(waiting.node); if (peer) try { await peerFetch(cfg, `${peer.url}/api/jobs/${waiting.remoteId}/decide`, { method: 'POST', body: dl ? { action: 'download', which: dl } : { action: 'go', model: choice?.model || '' } }) } catch {} }
    else decide(waiting, decision)
    return followJob(waiting, b, res, true, true)
  }
  if (spoken && !waiting && goRequest(t1) && taskFromOffer(b.messages, t1)) return replyText(b, res, 'I do not start a build by voice. Type go, or use the button.')
  if (!spoken && !waiting && goRequest(t1)) {
    const offered = taskFromOffer(b.messages, t1)
    if (offered) {
      const projectName = wantsNewProject(offered) || wantsNewProject(t1) ? offered.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 40) || name : name
      const started = await startJob({ project: projectName, task: offered })
      if (!started || started.status === 'error' || started.status === 'cancelled') return replyText(b, res, started?.result || 'The job did not start.')
      return followJob(started, b, res, false)
    }
  }
  const exM = t1.length <= 80 && t1.match(/^\/?(?:exclude|without|skip|don'?t use|do not use)\s+(.+?)\s*[.!]*$/i)
  const exNames = exM ? exM[1].split(/\s*(?:,|\band\b|\s)\s*/i).filter(Boolean) : []
  if (!spoken && exM && exNames.length && exNames.every(n => /^[\w.:\/-]+$/.test(n))) {
    if (waiting && waiting.task) {                      // re-plan the pending job without those models
      const old = waiting; await cancelJob(old, `replaced: excluding ${exNames.join(', ')}`)
      const nj = await startJob({ project: old.project, task: old.task, exclude: [...(old.exclude || []), ...exNames] })
      return followJob(nj, b, res, false)
    }
    sessionExclude.push(...exNames); return replyText(b, res, `🚫 Noted: I won't use ${exNames.join(', ')} for your next job. (To exclude permanently, add them to \`router.exclude\` in ~/.config/aime/config.json or \`exclude\` in a project's .aime/project.json.)`)
  }
  const asked = statusRequest(t1)
  if (asked?.kind === 'active' || asked?.kind === 'project') {
    const list = [...jobs.values()].sort((a, c) => c.started - a.started)
    const hit = asked.kind === 'project' ? list.find(j => j.project === asked.project) : latest(isActive)
    if (asked.kind === 'active' && !hit) { /* no job: answer as chat */ }
    else return replyText(b, res, hit ? activeJobReport(hit) : `No job for ${asked.project}.`)
  }
  const sm = task.trim().match(/^\/?(status|progress|check|result|attach|resume)\b(?:\s+(?:of\s+)?(?:job\s+)?([0-9a-f]{6,36}))?\s*[?.!]*$/i)
  const voice = !sm && b.aime_voice === true               // spoken question from the desktop app: always a short direct answer, never an agent job
  const prevJob = !sm && !voice && !waiting ? jobFromHistory(b.messages) : null
  if (prevJob && !SMALLTALK.test(t1)) {                  // 2.0.3: a reply to a job continues that job in agent mode on its coder model
    if (isActive(prevJob)) return replyText(b, res, `Job **${prevJob.id.slice(0, 8)}** is still running. Send \`status ${prevJob.id.slice(0, 8)}\` to watch it, or \`stop\` to stop it, then send your change again.`)
    const question = isConversational(task)
    const follow = `This continues job ${prevJob.id.slice(0, 8)} in this project. The original task was:\n${String(prevJob.task || '').slice(0, 1500)}\n\nThe user now says:\n${task}\n\n` +
      (question ? 'Answer by reading the real project files and running them if needed. Do not guess.' : 'Open the existing project files, make this change with the write/edit tools, run the program to check it, and end with TASK COMPLETE.')
    const coder = prevJob.model?.model ? { provider: prevJob.model.provider, model: prevJob.model.model } : undefined
    const nj = await startJob({ project: prevJob.project, task: follow, model: coder })
    if (!nj || nj.status === 'error' || nj.status === 'cancelled') return replyText(b, res, nj?.result || 'The follow-up job did not start.')
    return followJob(nj, b, res, false)
  }
  if (!sm && (voice || isConversational(task))) {            // plain question / chat: one-shot answer on the project model, no agent run
    const proj = loadProject(projectDir(name), cfg)
    const history = (b.messages || []).filter(m => m.role !== 'system')
    let m = proj.model, prefix
    if (proj.auto) {
      const { cls, d } = await routeFor(task, true)
      if (!d.pick) {
        if (voice) {
          console.error('voice: no model backend; ollama is not reachable and no peer has a model')
          return replyText(b, res, 'I heard you, but no model is running. Ollama is not installed, and this app does not include one.')
        }
        return send(res, 200, { id: 'aime', object: 'chat.completion', model: b.model, choices: [{ index: 0, message: { role: 'assistant', content: M.describe(d, cls) + '\n\nNo installed model fits in free memory right now; close some apps and try again.' }, finish_reason: 'stop' }] })
      }
      m = { provider: d.pick.provider, model: d.pick.model }; prefix = M.describe(d, cls)
      const un = await prepareLocal(m); if (un.unloaded.length) prefix += `\n🧹 Unloaded ${un.unloaded.join(', ')} to make room`
    } else {
      prefix = ''
      console.log(`Project override: using ${m.provider}/${m.model} (set in .aime/project.json)`)
    }
    const { aime_voice, ...rest } = b
    const notes = readMemoryNotes()
    const chatOpts = { keepAlive: '15m', think: false }
    if (!proj.auto && M.profile({ model: m.model }).caps.reason) delete chatOpts.think
    if (voice) {
      try { return await router.proxyChat({ ...rest, model: `${m.provider}/${m.model}`, messages: [{ role: 'system', content: withMemory(voiceSystem(), notes) }, ...history.slice(-6)], tools: undefined }, res, chatOpts) }
      catch (e) {
        console.error('voice: model request failed:', e?.message || e)
        if (!res.headersSent) return replyText(b, res, 'I heard you, but the model did not answer. Ollama is not reachable.')
        throw e
      }
    }
    const shown = chatPrefix(prefix)
    return router.proxyChat({ ...rest, model: `${m.provider}/${m.model}`, messages: [{ role: 'system', content: withMemory(CHAT_SYSTEM, notes) }, ...history], tools: undefined }, res, { ...chatOpts, scrub: scrubFakeClaims, ...(shown ? { prefix: '*' + shown.replace(/\n/g, '*  \n*') + '*' } : {}) })
  }
  let job
  if (sm) {                                            // reattach to a running or finished job
    const list = [...jobs.values()].sort((a, c) => c.started - a.started)
    job = sm[2] ? list.find(x => x.id.startsWith(sm[2].toLowerCase())) : list[0]
    if (!job) return replyText(b, res, sm[2] ? `No job with ID ${sm[2]}.` : 'No jobs yet.')
  } else job = await startJob({ project: name, task })
  return followJob(job, b, res, !!sm)
}

const replyText = (b, res, text) => b.stream
  ? (res.writeHead(200, { 'content-type': 'text/event-stream' }), res.write(`data: ${JSON.stringify({ object: 'chat.completion.chunk', model: b.model, choices: [{ index: 0, delta: { role: 'assistant', content: text }, finish_reason: null }] })}\n\n`), res.end('data: {"object":"chat.completion.chunk","choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n'))
  : send(res, 200, { id: 'aime', object: 'chat.completion', model: b.model, choices: [{ index: 0, message: { role: 'assistant', content: text }, finish_reason: 'stop' }] })

// Stream a job to the client. The job itself never depends on this connection: if the client drops (or we detach at the
// window limit, because Open WebUI aborts a reply after AIOHTTP_CLIENT_TIMEOUT = 300 s), the job keeps running and is saved.
async function followJob(job, b, res, reattached, quiet = false) {
  const sse = !!b.stream, windowMs = ((!cfg.streamWindowSec || cfg.streamWindowSec === 270) ? 900 : cfg.streamWindowSec) * 1000, id8 = job.id.slice(0, 8)
  let gone = false; res.on('close', () => { gone = true })
  const chunk = (content, finish = null) => { if (!gone && !res.writableEnded) res.write(`data: ${JSON.stringify({ id: job.id, object: 'chat.completion.chunk', created: Math.floor(Date.now() / 1000), model: b.model, choices: [{ index: 0, delta: content ? { content } : {}, finish_reason: finish }] })}\n\n`) }
  let lastOut = Date.now(), sub = null
  const say = line => { if (!sse) return; chunk(line + '  \n'); lastOut = Date.now() }
  try {
    if (sse) {
      res.writeHead(200, { 'content-type': 'text/event-stream; charset=utf-8', 'cache-control': 'no-cache, no-transform', connection: 'keep-alive', 'x-accel-buffering': 'no' })
      res.socket?.setNoDelay(true); res.flushHeaders?.(); res.write(': stream open\n\n')
      const stateLabel = job.awaiting ? 'waiting for you' : (job.status === 'pending' ? 'starting' : job.status)
      const lead = !reattached && job.status !== 'error' && job.status !== 'cancelled' ? `Starting job ${id8} in ${job.project}. ` : ''
      chunk(`*${lead}AIME job ${id8} on ${job.node} (${job.model?.provider || ''}/${job.model?.model || ''})${reattached ? ` - ${stateLabel}` : ''}*  \n`)
      const ctx = {}; job.subs ||= new Set()
      sub = ev => { const l = progressLine(ev, ctx); if (l) say(l) }
      const past = quiet ? [] : reattached && !job.awaiting ? job.events.slice(-8) : job.events
      for (const ev of past) sub(ev)
      if (isActive(job)) job.subs.add(sub)
    }
    const t0 = Date.now()
    while (isActive(job) && !gone) {
      if (job.awaiting) {            // plan shown, waiting for the user's reply: end this stream cleanly, they answer in the next message
        if (!sse) break
        await new Promise(r => setTimeout(r, 300)); chunk(`\n\n_Job ${id8}: Waiting for you: press Go or pick a model._`); chunk('', 'stop'); return
      }
      await new Promise(r => setTimeout(r, 500))
      if (sse && Date.now() - lastOut >= 15000) say(`⏳ still working… ${Math.round((Date.now() - job.started) / 1000)}s`)
      if (sse && Date.now() - t0 >= windowMs) {
        chunk(`\n\n---\n\n⏱ **Detaching from this chat** (chat window limit reached, 15 minutes by default). Job **${id8}** keeps running in the background and its result is saved.  \nSend **\`status ${id8}\`** here to reattach (live progress, then the final answer), or open the AIME GUI → Jobs.`)
        chunk('', 'stop'); return
      }
    }
    if (gone) { if (job.status === 'pending' && !job.awaiting && !reattached) await cancelJob(job, 'chat stopped during the pre-start pause'); return }
    if (job.awaiting && !sse) return send(res, 200, { id: job.id, object: 'chat.completion', model: b.model, choices: [{ index: 0, message: { role: 'assistant', content: job.events.filter(e => e.type === 'route').slice(-12).map(e => e.text).join('\n') + `\n\n_Job ${id8}: Waiting for you: press Go or pick a model._` }, finish_reason: 'stop' }] })
    const text = agentSummary(job)
    if (sse) { chunk('\n\n---\n\n' + text); chunk('', 'stop') }
    else send(res, 200, { id: job.id, object: 'chat.completion', created: Math.floor(Date.now() / 1000), model: b.model, choices: [{ index: 0, message: { role: 'assistant', content: text }, finish_reason: 'stop' }] })
  } catch (e) {
    console.error('followJob error:', e)
    if (sse) { chunk(`\n\n⚠️ Stream error: ${e.message}. Job **${id8}** is unaffected; send \`status ${id8}\` to check it.`); chunk('', 'stop') }
    else if (!res.headersSent) send(res, 500, { error: { message: e.message } })
  } finally {
    if (sub) job.subs?.delete(sub)
    saveJob(job)
    if (sse && !res.writableEnded) res.end('data: [DONE]\n\n')
  }
}

async function handle(req, res, surface) {
  const url = new URL(req.url, 'http://127.0.0.1'); const p = url.pathname
  if (p.startsWith('/v1/')) res.on('finish', () => console.log(`${formatLocal()} ${req.socket.remoteAddress} ${req.method} ${p} -> ${res.statusCode}`))
  try {
    if (surface === 'peer') {
      if (!peerHostAllowed(cfg, req.socket.remoteAddress)) return send(res, 403, { error: 'forbidden' })
      if (!peerPathAllowed(p, { remoteJobs: cfg.peer?.remoteJobs === true })) return send(res, 404, { error: 'not found' })
    } else {
      const gate = localGate({ method: req.method, path: p, unix: req.aimeUnix === true, remoteAddress: req.socket.remoteAddress, host: req.headers.host, origin: req.headers.origin, secFetchSite: req.headers['sec-fetch-site'] })
      if (!gate.ok) return send(res, gate.status, { error: gate.error })
      if (req.method === 'OPTIONS') return send(res, 403, { error: 'forbidden origin' })
      if (req.aimeUnix !== true) {
        const uid = readClientUid(req.socket.remotePort, req.socket.localPort)
        const mine = process.getuid?.()
        if (uid != null && mine != null && uid !== mine) return send(res, 403, { error: 'forbidden' })
        req.aimeSameUser = uid != null && uid === mine
      } else req.aimeSameUser = true
    }
    if (p === '/assets/fonts/VT323-Regular.ttf') { res.writeHead(200, { 'content-type': 'font/ttf', 'cache-control': 'max-age=86400' }); return res.end(fs.readFileSync(path.join(HERE, '..', 'assets', 'fonts', 'VT323-Regular.ttf'))) }
    if (p === '/' || p === '/index.html') {
      const headers = {
        'content-type': 'text/html; charset=utf-8',
        'cache-control': 'no-store',
      }
      // The cookie is the API token. Hand it only to this user's TCP connection or the 0600 socket.
      if (req.aimeSameUser) headers['set-cookie'] = `aime_session=${sessionToken()}; HttpOnly; SameSite=Strict; Path=/; Max-Age=43200`
      res.writeHead(200, headers)
      return res.end(fs.readFileSync(path.join(HERE, '..', 'gui', 'index.html')))
    }
    if (p === '/api/peer/info') {
      if (surface !== 'peer' && !authed(req)) return send(res, 401, { error: 'unauthorized' })
      return send(res, 200, await selfInfo())
    }
    // loopback-only LLM endpoint used by dsh: /llm/<project>/<provider>/v1/chat/completions (adds tool-call repair)
    const lm = p.match(/^\/llm\/([^/]+)\/([^/]+)\/v1\/chat\/completions$/)
    if (lm && req.method === 'POST') {
      if (!['127.0.0.1', '::1', '::ffff:127.0.0.1'].includes(req.socket.remoteAddress)) return send(res, 403, { error: 'loopback only' })
      const projName = decodeURIComponent(lm[1])
      const proj = loadProject(projectDir(projName), cfg), provider = decodeURIComponent(lm[2]), b = await body(req)
      const noteErr = msg => { const s = llmErr.get(projName); if (s) { s.count++; s.last = String(msg || '').slice(0, 160) } }
      const ep = router.endpoint(provider, proj.providers)
      const ctrl = bindAbort(req, res)
      if (!ep.viaPeer) {
        const gate = await admitLocalModel(b.model)
        if (!gate.ok) { noteErr(gate.error); return send(res, gate.status || 409, { error: { message: gate.error } }) }
      }
      const transport = router.transportFor(ep)
      return proxyWithRepair(ep, b.model, ep.viaPeer ? b : { ...b, keep_alive: '30m' }, res, { transport, signal: ctrl.signal, projectDir: proj.dir, onError: noteErr })
    }
    const rootPost = surface !== 'peer' && p === '/api/root-requests' && req.method === 'POST'
    if (surface !== 'peer' && !authed(req) && !rootPost) return send(res, 401, { error: 'unauthorized' })
    // 2.0: the X API integration is gone. The Bots tab drafts posts and opens X in the browser instead.
    if (p === '/api/x' || p.startsWith('/api/x/')) return send(res, 410, { error: 'the X API was removed in AIME 2.0; use the Bots tab' })
    const peerJobs = surface !== 'peer' || cfg.peer?.remoteJobs === true
    if (p === '/v1/models') {
      const list = await v1Models()
      if (!peerJobs) list.data = list.data.filter(m => !startsAgentJob(m.id))
      return send(res, 200, list)
    }
    if (p === '/v1/chat/completions' && req.method === 'POST') {
      const b = await body(req)
      // With remote jobs off, a peer gets plain model chat only, never an agent job.
      if (surface === 'peer' && !peerCompletionAllowed(b.model, { remoteJobs: cfg.peer?.remoteJobs === true })) return send(res, 403, { error: { message: 'remote jobs are off on this machine' } })
      if (isAgentModel(b.model)) return agentCompletion(b, res)
      const ctrl = bindAbort(req, res)
      return router.proxyChat(b, res, { admit: model => admitLocalModel(model), signal: ctrl.signal })
    }
    if (p === '/api/status') {
      const status = { self: await selfInfo(), peers: peers.list(), deps: surface === 'peer' ? undefined : await deps.check(cfg) }
      if (surface !== 'peer') Object.assign(status, peerBook())
      return send(res, 200, status)
    }
    if (p === '/api/shutdown' && req.method === 'POST') {
      send(res, 200, { stopping: true })
      setTimeout(() => { try { process.kill(process.pid, 'SIGTERM') } catch { /* already stopping */ } }, 30)
      return
    }
    if (p === '/api/hardware' && req.method === 'GET') return send(res, 200, hardwarePublic())
    if (p === '/api/hardware/check' && req.method === 'POST') return send(res, 200, startHardwareCheck())
    if (p === '/api/unload' && req.method === 'POST') { const b = await body(req); return send(res, 200, { unloaded: await M.unloadOthers(ollamaBase(), b.keep) }) }
    if (p === '/api/ctx-variant' && req.method === 'POST') { const b = await body(req); return send(res, 200, { variant: await M.ensureCtxVariant(ollamaBase(), b.model) }) }
    if (p === '/api/route' && req.method === 'POST') { const b = await body(req); const { cls, d } = await routeFor(b.task || '', M_isConv(b.task)); return send(res, 200, { class: cls, pick: d.pick && { provider: d.pick.provider, model: d.pick.model, node: d.pick.node, strength: d.pick.strength }, why: d.why, line: M.describe(d, cls), stronger: (d.stronger || []).map(c => c.model), skipped: (d.skipped || []).map(x => ({ model: x.c.model, why: x.fit.why })), candidates: (d.ranked || []).map(c => ({ model: c.model, node: c.node, strength: c.strength, caps: c.caps, fit: c.fit.why })) }) }
    if (p === '/api/models') return send(res, 200, await router.allModels())
    if (p === '/api/discover' && req.method === 'GET') {
      const q = url.searchParams.get('q') || ''
      const lib = await catalog.searchLibrary(q)
      let hf = readHfCache()
      let online = !!lib.online
      if (process.env.AIME_CATALOG_OFFLINE !== '1') {
        try {
          const live = []
          const repo = hfRepoId(q)
          if (repo) {
            const r = await fetch('https://huggingface.co/api/models/' + repo.split('/').map(encodeURIComponent).join('/') + '?blobs=true', { signal: AbortSignal.timeout(6000) })
            if (r.ok) { live.push(...parseHfModels([await r.json()])); online = true }
          }
          for (const term of hfSearchTerms(repo ? repo.split('/')[1] : q)) {
            const r = await fetch('https://huggingface.co/api/models?search=' + encodeURIComponent(term) + '&filter=gguf&limit=40&sort=downloads&full=true', { signal: AbortSignal.timeout(6000) })
            if (r.ok) { live.push(...parseHfModels(await r.json())); online = true }
          }
          if (live.length) {
            const byName = new Map([...readHfCache(), ...live].map(e => [e.name, e]))
            hf = [...byName.values()].slice(-2000); writeHfCache(hf)
          }
        } catch { /* the cached catalog still answers */ }
      }
      const mem = { ...M.memInfo(), reclaimGB: 0 }
      const found = discoverResult([...catalog.load(), ...hf], {
        query: q, task: url.searchParams.get('task') || '', onlyFit: url.searchParams.get('fit') === '1',
        maxGB: Number(url.searchParams.get('maxgb') || 0) || 0,
        nodeMem: mem, rc: cfg.router || {},
      })
      return send(res, 200, { rows: found.rows, count: found.count, offline: !online })
    }
    if (p === '/api/discover/pull' && req.method === 'POST') {
      const b = await body(req)
      const name = b.source === 'huggingface' && !String(b.model || '').startsWith('hf.co/') ? `hf.co/${b.model}` : String(b.model || '')
      if (!pullAllowed(name, b.confirm === true)) return send(res, 400, { error: 'confirm the download first' })
      enqueuePull(name)
      return send(res, 200, { started: true, model: name })
    }
    if (p === '/api/discover/progress' && req.method === 'GET') {
      const since = Math.max(0, Number(url.searchParams.get('since') || 0) || 0)
      return send(res, 200, {
        lines: pullState.lines.slice(since),
        next: pullState.lines.length,
        done: pullState.done && !pullActive && pullQueue.length === 0,
        model: pullState.model,
        error: pullState.error,
      })
    }
    if (p === '/api/models/remove' && req.method === 'POST') {
      const b = await body(req)
      const plan = removalPlan(b.model, b.confirm === true, DATA_DIR)
      if (!plan.ok) return send(res, 400, { error: plan.error })
      if (plan.kind === 'gguf') {
        try { fs.unlinkSync(plan.path) } catch { return send(res, 400, { error: 'could not delete the file' }) }
        return send(res, 200, { removed: true, kind: 'gguf' })
      }
      const gone = await post(ollamaBase() + '/api/delete', {}, { model: plan.model })
      const text = await gone.text()
      if (!gone.ok) return send(res, 400, { error: (text || 'ollama did not remove it').slice(0, 200) })
      return send(res, 200, { removed: true, kind: 'ollama' })
    }
    if (p === '/api/deps') { const s = await deps.check(cfg); return send(res, 200, { status: s, plan: deps.plan(s) }) }
    if (p === '/api/deps/install' && req.method === 'POST') { const b = await body(req); const st = (deps.plan(await deps.check(cfg))).find(x => x.cmd === b.step?.cmd); if (!st) return send(res, 400, { error: 'unknown step: only steps from /api/deps are accepted' }); return send(res, 200, await deps.install(st, b.consent === true)) }
    if (p === '/api/projects' && req.method === 'GET') return send(res, 200, listProjects())
    if (p === '/api/projects' && req.method === 'POST') {
      const b = await body(req); const dir = projectDir(b.name); initProject(dir, b.model || cfg.defaultModel)
      if (b.model || b.runOn || b.fallbacks) {
        const f = path.join(dir, '.aime', 'project.json'); const j = JSON.parse(fs.readFileSync(f))
        const model = b.model ? asModel(b.model, cfg.defaultModel) : undefined
        const fallbacks = Array.isArray(b.fallbacks) ? b.fallbacks.map(item => asModel(item, null)).filter(Boolean) : undefined
        Object.assign(j, Object.fromEntries(Object.entries({ model, runOn: b.runOn, fallbacks }).filter(([, v]) => v)))
        fs.writeFileSync(f, JSON.stringify(j, null, 2))
      }
      return send(res, 200, loadProject(dir, cfg))
    }
    if (p === '/api/jobs' && req.method === 'POST') { const j = await startJob(await body(req)); return send(res, 200, { id: j.id, node: j.node, status: j.status }) }
    if (p === '/api/jobs') return send(res, 200, [...jobs.values()].map(({ events, subs, proc, _decide, files, ...j }) => ({ ...j, files: files ? [...files.keys()] : [] })).reverse())
    if (p === '/api/root-requests' && req.method === 'POST') {
      const b = await body(req)
      const jobTok = String(req.headers['x-aime-job'] || '')
      const owned = b.job && jobTokens.get(b.job) && bearerMatches(`Bearer ${jobTok}`, jobTokens.get(b.job))
      if (!authed(req) && !owned) return send(res, 401, { error: 'unauthorized' })
      if (owned && b.job) { const r = addRootRequest(b); return send(res, 200, { ok: true, id: r?.id }) }
      if (!authed(req)) return send(res, 401, { error: 'unauthorized' })
      const r = addRootRequest(b); return send(res, 200, { ok: true, id: r?.id })
    }
    if (p === '/api/root-requests') {
      expireRootRequests()
      const all = url.searchParams.get('all')
      return send(res, 200, [...rootRequests.values()].filter(r => all || r.status === 'pending'))
    }
    const rr = p.match(/^\/api\/root-requests\/(\w+)\/result$/)
    if (rr && req.method === 'POST') {
      const r = rootRequests.get(rr[1]); if (!r) return send(res, 404, { error: 'no such request' })
      if (r.status === 'expired') return send(res, 410, { error: 'expired' })
      const bd = await body(req)
      r.status = ['approved-ran', 'denied', 'failed'].includes(bd.status) ? bd.status : 'denied'
      r.exit = bd.exit; r.output = String(bd.output || '').slice(0, 2000); r.finished = Date.now()
      const outcome = r.status === 'denied' || r.exit === 126 || r.exit === 127 ? 'denied' : 'approved'
      try {
        appendAudit(DATA_DIR, {
          source: 'agent', feature: `Agent job ${String(r.job || 'unknown').slice(0, 8)}`, action: r.command,
          why: 'You opened this queued request.', outcome, when: r.finished,
        })
      } catch { /* result is still recorded on the request */ }
      const j = jobs.get(r.job); if (j) emit(j, { type: 'route', text: `🔐 Root request \`${r.command}\`: ${r.status}` }); return send(res, 200, r)
    }
    const cst = p.match(/^\/api\/jobs\/client\/([\w-]+)\/stop$/)
    if (cst && req.method === 'POST') {
      const j = existingClientJob(jobs.values(), cst[1])
      if (!j) return send(res, 200, { stopped: false })
      return send(res, 200, { stopped: await cancelJob(j, 'sender gave up') })
    }
    const ms = p.match(/^\/api\/jobs\/([\w-]+)\/(stop|decide)$/)
    if (ms && req.method === 'POST') {
      const j = jobs.get(ms[1]); if (!j) return send(res, 404, { error: 'no such job' })
      if (ms[2] === 'stop') return send(res, 200, { stopped: await cancelJob(j, 'stopped from the GUI/API') })
      const bd = await body(req); const v = bd.action === 'download' ? { download: bd.which || 1 } : (bd.model ? { model: bd.model } : 'go')
      if (bd.model) { const picked = chooseGoModel([j.model].filter(m => m?.model), bd.model, cfg.nodeName); if (picked.model) j.model = picked.model }
      if (j.remoteId) { const peer = peers.get(j.node); if (peer) await peerFetch(cfg, `${peer.url}/api/jobs/${j.remoteId}/decide`, { method: 'POST', body: bd }).catch(() => {}); return send(res, 200, { ok: true }) }
      return send(res, 200, { ok: decide(j, v) })
    }
    const m = p.match(/^\/api\/jobs\/([\w-]+)$/); if (m) { const j = jobs.get(m[1]); if (!j) return send(res, 404, { error: 'no such job' }); const { subs, proc, _decide, files, ...pub } = j; return send(res, 200, { ...pub, files: files ? [...files] : [] }) }
    if (surface === 'local' && p === '/api/peers/setup' && req.method === 'GET') return send(res, 200, peerSetupView())
    if (surface === 'local' && p === '/api/peers/setup' && req.method === 'POST') {
      try { applyPeerSetup(await body(req)) } catch (e) { return send(res, 400, { error: e.message }) }
      return send(res, 200, peerSetupView())
    }
    if (surface === 'local' && p === '/api/peers/test' && req.method === 'POST') {
      const b = await body(req)
      const problem = peerTargetError(b.url || b.address || '')
      if (problem) return send(res, 400, { ok: false, reason: 'rejected', error: problem, message: problem })
      let url
      try { url = parsePeerInput(b.url || b.address || '') } catch (e) { return send(res, 400, { ok: false, reason: 'rejected', error: e.message, message: e.message }) }
      const typed = b.apiKey == null ? '' : String(b.apiKey).trim().toLowerCase()
      if (b.apiKey != null && typed && !pairingAcceptable(typed)) return send(res, 400, { ok: false, reason: 'rejected', error: 'That pairing code is not valid. Generate a code on one machine and type that same code here.', message: 'That pairing code is not valid. Generate a code on one machine and type that same code here.' })
      const key = typed || cfg.apiKey
      if (!key) return send(res, 400, { ok: false, reason: 'rejected', error: 'enter the pairing code first', message: 'enter the pairing code first' })
      try {
        const r = await peerFetch({ ...cfg, apiKey: key }, url + '/api/peer/info', { timeout: 4000, listed: false })
        if (!r.ok) {
          const message = peerResultMessage({ ok: false, reason: 'unreachable' })
          return send(res, 200, { ok: false, url, reason: 'unreachable', message, name: '' })
        }
        const info = await r.json()
        const name = String(info?.name || '').slice(0, 80)
        peers.noteIdentity(name, url)
        const message = peerResultMessage({ ok: true, name })
        return send(res, 200, { ok: true, url, reason: 'connected', name, message, fingerprint: keyFingerprint(key) })
      } catch (e) {
        const reason = peerFailureKind(e)
        const message = peerResultMessage({ ok: false, reason })
        return send(res, 200, { ok: false, url, reason, message, name: '' })
      }
    }
    if (surface === 'local' && p === '/api/peers/scan' && req.method === 'POST') {
      if (!cfg.peer) cfg.peer = {}
      cfg.peer.scanning = true
      clearTimeout(scanListen)
      scanListen = setTimeout(() => { if (cfg.peer) cfg.peer.scanning = false }, 20000)
      scanListen.unref?.()
      const own = discoveryOwnAddresses()
      const found = await scanLan(1200, own)
      // A beacon reply is not a TLS-PSK handshake. It must not mark Connected,
      // warn about a shared name, or ask to move a saved address.
      return send(res, 200, scanResponse(found, peerBook(), own))
    }
    send(res, 404, { error: 'not found' })
  } catch (e) { if (!res.headersSent) send(res, e.status || 500, { error: e.message }); else res.end(); if (e.status === 413 || e.status === 408) req.destroy() }
}

const server = http.createServer((req, res) => handle(req, res, 'local'))
server.requestTimeout = 0; server.timeout = 0; server.keepAliveTimeout = 120000; server.headersTimeout = 20000
server.on('error', e => { console.error(e); process.exit(1) })
let peerSrv = null
let beacon = null
let scanListen = null
function peerBook() {
  const lockouts = lockedOutPeers()
  const savedPeers = peerAllowlist(cfg).map(url => {
    const st = statusForSaved(url, peers.outcome(url), lockouts)
    return { url, name: (cfg.peers?.names || {})[url] || '', status: st.label, state: st.status }
  })
  return { savedPeers, lockouts, moves: peers.moveList(), sameName: peers.sameName || null }
}
function peerSetupView() {
  const key = String(cfg.apiKey || '')
  const problem = pairingProblem(key)
  const book = peerBook()
  return {
    enabled: !!cfg.peer?.enabled, port: cfg.peer?.port || PEER_PORT, portOpen: peerPortEnabled(cfg), hasKey: !!key,
    legacy: problem === 'short',
    warning: problem === 'short'
      ? 'This pairing code is the old short kind. Port 8766 stays closed until you generate a new code. The other computer needs the new code too.'
      : (problem === 'invalid' ? 'The pairing code is not valid. Generate a new code. Port 8766 stays closed.'
        : (cfg.peer?.enabled && pairingAcceptable(key) && peerAllowlist(cfg).length === 0
          ? 'Add the other machine to open the peer port. Until that address is listed, the port answers only to refuse the connection. Only a private network address can be added.'
          : '')),
    fingerprint: keyFingerprint(key),
    allow: book.savedPeers,
    ...book,
    hint: 'The window stays on 127.0.0.1. LAN access is off until you turn it on here and on the other machine. Both sides enter the same pairing code and add each other. Nothing connects before that. Allow TCP 8766 and UDP 8767 from the local network only. Do not open them to the internet.'
  }
}
function writePeerConfig() {
  const file = path.join(CONFIG_DIR, 'config.json')
  let cur = {}
  try { cur = JSON.parse(fs.readFileSync(file, 'utf8')); if (!cur || typeof cur !== 'object' || Array.isArray(cur)) cur = {} } catch { cur = {} }
  cur.apiKey = cfg.apiKey || ''
  cur.peer = { ...(cur.peer || {}), enabled: !!cfg.peer?.enabled, port: cfg.peer?.port || PEER_PORT }
  cur.peers = { ...(cur.peers || {}), allow: peerAllowlist(cfg), names: cfg.peers?.names || {} }
  fs.mkdirSync(CONFIG_DIR, { recursive: true })
  fs.writeFileSync(file, JSON.stringify(cur, null, 2), { mode: 0o600 })
  try { fs.chmodSync(file, 0o600) } catch { /* the mode flag is enough on a normal disk */ }
}
function reopenPeer() {
  try { peerSrv?.close() } catch { /* already closed */ }
  peerSrv = null
  if (peerPortEnabled(cfg)) {
    peerSrv = listenPeer(cfg, (req, res) => handle(req, res, 'peer'))
    peerSrv.on('error', e => console.error('peer port', e.message))
  }
  const wantBeacon = !!(cfg.peer?.enabled && cfg.apiKey)
  if (wantBeacon && !beacon) { try { beacon = startBeacon(() => cfg) } catch (e) { console.error('discovery', e.message) } }
  if (!wantBeacon && beacon) { try { beacon.close() } catch { /* ignore */ } beacon = null }
}
function applyPeerSetup(b) {
  const allow = []
  const names = { ...(cfg.peers?.names || {}) }
  const seed = Array.isArray(b.allow) ? b.allow : peerAllowlist(cfg)
  for (const item of seed) allow.push(parsePeerInput(typeof item === 'string' ? item : item?.url))
  if (b.names && typeof b.names === 'object') for (const [k, v] of Object.entries(b.names)) names[parsePeerInput(k)] = String(v || '').slice(0, 80)
  if (b.remove) {
    const url = parsePeerInput(b.remove)
    const i = allow.indexOf(url); if (i >= 0) allow.splice(i, 1); delete names[url]
  }
  if (b.add) {
    const url = parsePeerInput(b.add.url || b.add.address || b.add)
    const problem = peerTargetError(url, ownLanAddresses(), { allowLoopback: true })
    if (problem) throw new Error(problem)
    if (!allow.includes(url)) allow.push(url)
    if (b.add.name) names[url] = String(b.add.name).slice(0, 80)
  }
  for (const k of Object.keys(names)) if (!allow.includes(k)) delete names[k]
  const enabled = b.enabled == null ? !!cfg.peer?.enabled : !!b.enabled
  let apiKey = cfg.apiKey || ''
  const remember = key => {
    const file = pairingSecretPath()
    fs.mkdirSync(path.dirname(file), { recursive: true })
    fs.writeFileSync(file, key + '\n', { mode: 0o600 })
    try { fs.chmodSync(file, 0o600) } catch { /* mode flag */ }
  }
  let keyChanged = false
  if (b.generate) {
    apiKey = newPairingSecret()
    remember(apiKey)
    keyChanged = true
  } else if (b.apiKey != null) {
    const typed = String(b.apiKey).trim().toLowerCase()
    if (!pairingAcceptable(typed)) throw new Error('That pairing code is not valid. Generate a code on one machine and type that same code here.')
    apiKey = typed
    remember(apiKey)
    keyChanged = true
  }
  if (keyChanged) clearHandshakeFailures()
  if (enabled && !pairingAcceptable(apiKey)) throw new Error('Set a pairing code first. Generate one here, or type the code from the other machine.')
  cfg.apiKey = apiKey
  cfg.peer = { ...(cfg.peer || {}), enabled, port: cfg.peer?.port || PEER_PORT }
  cfg.peers = { ...(cfg.peers || {}), allow, names }
  writePeerConfig()
  reopenPeer()
}
function sensorReading() {
  const profile = hardware || {}
  const gpu = profile.gpus?.[0] || {}
  return { cpuC: profile.temps?.cpuC, gpuC: profile.temps?.gpuC ?? gpu.tempC, powerW: gpu.powerLimitW, smClock: gpu.smClock, throttling: !!gpu.throttling, xid: false, verifyOk: true }
}
function startHardwareCheck() {
  if (hardwareCheck) return { started: false, reason: 'A hardware check is already running.' }
  const log = H.openLog(path.join(DATA_DIR, 'hardware-check.log'))
  const marker = path.join(DATA_DIR, 'hardware-check.active')
  fs.mkdirSync(DATA_DIR, { recursive: true })
  fs.writeFileSync(marker, H.CHECK_TIERS[0].id)
  let state = H.openCheck(Date.now())
  hardwareCheck = setInterval(() => {
    try { hardware = { ...(hardware || {}), ...H.readMachine(), limits: hardware?.limits || null, uncleanTier: hardware?.uncleanTier || null } } catch { /* keep the last profile */ }
    const tier = H.CHECK_TIERS[state.tierIndex]
    const reading = sensorReading()
    if (tier?.id === 'ram' && !state.ramVerified) {
      reading.verifyOk = H.allocateAndVerify()
      state = { ...state, ramVerified: true }
    }
    if (tier?.id?.startsWith('gpu') && !(hardware?.gpus || []).length) reading.skip = true
    const next = H.stepCheck(state, reading, Date.now())
    log.write(next.line)
    fs.writeFileSync(marker, tier?.id || 'done')
    state = next
    if (!next.done) return
    clearInterval(hardwareCheck)
    hardwareCheck = null
    try { fs.unlinkSync(marker) } catch { /* already gone */ }
    const limits = next.aborted ? H.unsafeAfterCrash(next.aborted.tier).limits : next.limits
    hardware = { ...(hardware || {}), limits, uncleanTier: next.aborted ? next.aborted.tier : null }
    try { fs.writeFileSync(path.join(DATA_DIR, 'hardware-profile.json'), JSON.stringify(hardware)) } catch { /* profile remains in memory */ }
    log.close()
  }, 2000)
  return { started: true }
}
reopenPeer()
try { loadHardware() } catch { hardware = null }
setInterval(() => {
  if (![...jobs.values()].some(j => j.status === 'running')) return
  let fresh = null
  try { fresh = H.readMachine() } catch { fresh = null }
  if (fresh) hardware = H.refreshVolatile(hardware, fresh)
  const temps = hardware?.temps || {}
  const guard = H.thermalGuard(thermalHistory, { t: Date.now(), cpuC: temps.cpuC, gpuC: temps.gpuC })
  thermalHistory = guard.history
  thermalPause = guard.pause
  thermalParallel = guard.parallelism
}, 2000).unref()
server.listen(cfg.listen.port, LOCAL_HOST, () => {
  try {
    fs.writeFileSync(path.join(path.dirname(sockPath), 'server.pid'), `${process.pid}\n${buildId()}\n`, { mode: 0o600 })
  } catch { /* handover still works without the pid file */ }
  console.log(`AIME ${cfg.nodeName} local http://${LOCAL_HOST}:${cfg.listen.port}  (GUI at /, OpenAI API at /v1)`)
  if (peerSrv) console.log(`AIME peer port ${cfg.peer.port}/tcp (TLS, LAN allowlist only)`)
  peers.start()
})
const sockPath = socketPath()
try { fs.unlinkSync(sockPath) } catch { /* first start */ }
// Only this listener marks a request as the Unix socket. The socket file is 0600, so the kernel has already checked the user.
const localSock = http.createServer((req, res) => { req.aimeUnix = true; handle(req, res, 'local') })
localSock.listen(sockPath, () => { try { fs.chmodSync(sockPath, 0o600) } catch { /* mode flag */ } })
const stop = () => { for (const j of jobs.values()) if (isActive(j)) saveJob(j); peers.stop(); server.close(); peerSrv?.close(); try { beacon?.close() } catch { /* ignore */ }; process.exit(0) }
process.on('SIGINT', stop); process.on('SIGTERM', stop)
