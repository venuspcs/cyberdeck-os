// Auto model router ("aime-agent/auto"): discovers every installed model (local Ollama, LAN peers, extra
// OpenAI-compatible providers), tags capabilities, picks per task type, gates on free memory, unloads the
// previous model, and offers a stronger model to escalate to when a step fails.
import { hasNvidiaCard, procNvidiaGpus } from './nvidia.mjs'
import fs from 'node:fs'; import path from 'node:path'; import { spawnSync } from 'node:child_process'
import { CONFIG_DIR, DATA_DIR } from './config.mjs'
import { hostCmd, inFlatpak } from './deps.mjs'

// ---------- capability table (editable: ~/.config/aime/models.json) ----------
// family quality factor q; strength = q * paramsB^0.6 (so 7B coder ~3.2, 20B gpt-oss ~7.5, 30B qwen3-coder ~10.4).
// Flags: code (coding-tuned), reason (long-form reasoning/thinking), chat (good general chat).
export const FAMILIES = [
  [/qwen3[-.]?coder/i, { q: 1.35, code: true, reason: false }],
  [/devstral/i, { q: 1.3, code: true }],
  [/qwen2\.5[-.]?coder/i, { q: 1.0, code: true }],
  [/deepseek[-.]?coder|codestral|starcoder|codellama|codegemma|granite[-.]?code/i, { q: 0.9, code: true }],
  [/gpt[-.]?oss/i, { q: 1.25, reason: true }],
  [/deepseek[-.]?r1|qwq|magistral|phi4?[-.]?reason|\br1\b|think/i, { q: 1.1, reason: true }],
  [/qwen3\.?[5-9]|qwen3(?![-.]?coder)|glm[-.]?[45]|nemotron|kimi|minimax|muse|flint/i, { q: 1.2, reason: true }],
  [/gemma[-.]?[34]/i, { q: 1.0 }],
  [/llama3\.[123]|llama-?3/i, { q: 0.75 }],
  [/phi[-.]?[34]/i, { q: 0.9 }],
  [/mistral|mixtral|ministral/i, { q: 0.9 }],
  [/twil|tinyllama|smollm/i, { q: 0.5 }]
]
const EMBED = /embed|bge|minilm|rerank|nomic|mxbai|snowflake-arctic-embed/i
const AIME_VARIANT = /-aime:|^qwen-aime/i      // derived large-context copies AIME makes; never candidates themselves
const VISION_ONLY = /moondream|\bllava\b|bakllava|minicpm-v|qwen2?\.?5?vl|gemma-?3.*vision/i
export function isVisionOnly(m) {
  const name = m?.model || m?.name || ''
  const caps = m?.capabilities || []
  if (VISION_ONLY.test(name)) return true
  return caps.includes('vision') && !caps.includes('completion')
}

let tableCache
export function userTable() {
  if (tableCache) return tableCache
  try { tableCache = JSON.parse(fs.readFileSync(path.join(CONFIG_DIR, 'models.json'), 'utf8')) } catch { tableCache = {} }
  return tableCache
}
export function writeDefaultTable(models) {
  const f = path.join(CONFIG_DIR, 'models.json'); if (fs.existsSync(f)) return f
  const overrides = {}; for (const m of models) overrides[m.model] = { strength: m.strength, code: m.caps.code, reason: m.caps.reason, chat: m.caps.chat, note: 'edit freely; AIME re-reads this file on restart' }
  fs.mkdirSync(CONFIG_DIR, { recursive: true }); fs.writeFileSync(f, JSON.stringify({ exclude: [], overrides }, null, 2)); return f
}

export function paramsB(m) {
  const unit = text => {
    const tagged = String(text || '').match(/(\d+(?:\.\d+)?)\s*([mMbB])\b/)
    if (!tagged) return 0
    const n = parseFloat(tagged[1])
    return /m/i.test(tagged[2]) ? n / 1000 : n
  }
  const fromDetail = unit(m.params)
  if (fromDetail) return fromDetail
  const bare = parseFloat(String(m.params || '').replace(/[^\d.]/g, ''))
  if (bare) return bare
  const named = unit(m.model)
  if (named) return named
  return m.size ? Math.max(0.5, m.size / 0.6e9) : 7     // ~0.6 GB per billion params at Q4
}

const inflight = new Map()
export function modelKey(name) {
  return String(name || '').replace(/:latest$/i, '')
}
export function beginGeneration(name) {
  const key = modelKey(name)
  if (!key) return key
  inflight.set(key, (inflight.get(key) || 0) + 1)
  return key
}
export function endGeneration(name) {
  const key = modelKey(name)
  const left = (inflight.get(key) || 1) - 1
  if (left <= 0) inflight.delete(key)
  else inflight.set(key, left)
}
export function generationInFlight(name) {
  return (inflight.get(modelKey(name)) || 0) > 0
}

export function profile(m) {
  const fam = FAMILIES.find(([re]) => re.test(m.model))?.[1] || { q: 0.8 }
  const p = paramsB(m)
  const caps = { code: !!fam.code, reason: !!fam.reason, chat: !fam.code || p >= 7, tools: m.tools !== false && (m.capabilities ? m.capabilities.includes('tools') : true) }
  let strength = +(fam.q * Math.pow(p, 0.6)).toFixed(2)
  const o = userTable().overrides?.[m.model]
  if (o) { if (o.strength != null) strength = o.strength; for (const k of ['code', 'reason', 'chat', 'tools']) if (o[k] != null) caps[k] = o[k] }
  return { caps, strength, paramsB: p }
}

// ---------- hardware facts ----------
const NVIDIA_QUERY = ['--query-gpu=memory.free,memory.total', '--format=csv,noheader,nounits']

// MiB values from `nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits`.
// Ignores unit words and non-numeric lines such as [N/A].
export function parseNvidiaFreeMiB(text) {
  return parseNvidiaMem(text).map(row => row.free)
}
export function parseNvidiaMem(text) {
  const rows = []
  for (const line of String(text || '').split(/\r?\n/)) {
    const bits = line.split(',').map(part => part.trim())
    const free = bits[0]?.match(/^(\d+(?:\.\d+)?)/)
    if (!free) continue
    const total = bits[1]?.match(/^(\d+(?:\.\d+)?)/)
    rows.push({ free: Number(free[1]), total: total ? Number(total[1]) : 0 })
  }
  return rows
}
// Two models resident on one card, plus headroom. qwen3:8b plus another model on an 8 GB card fails this.
export function vramHolds(totalGB, sizes, headroomGB = 2) {
  const used = (sizes || []).reduce((sum, n) => sum + (Number(n) || 0), 0)
  const total = Number(totalGB) || 0
  return { ok: total > 0 && used + headroomGB <= total + 1e-9, used: +used.toFixed(1), total }
}

let lastVramLog = ''
let lastVramAt = 0
let nvidiaMissLogged = false
let nvidiaSkipUntil = 0   // 2.0.1: after a failed nvidia-smi probe, wait 10 minutes before spawning it again
function vramLog(line, { miss = false } = {}) {
  if (miss) {
    if (nvidiaMissLogged) return
    nvidiaMissLogged = true
  }
  const now = Date.now()
  if (line === lastVramLog) return   // 2.0.1: log only when the reading changes
  lastVramLog = line
  lastVramAt = now
  try {
    const dir = path.join(DATA_DIR, 'logs')
    fs.mkdirSync(dir, { recursive: true })
    const file = path.join(dir, 'install.log')
    fs.appendFileSync(file, line.replace(/\s+/g, ' ').trim() + '\n')
    try { fs.chmodSync(file, 0o600) } catch { /* the directory may already be private */ }
  } catch { /* a log failure must not hide the rest of the status */ }
}

function runHostNvidia(bin) {
  let spawnCmd, spawnArgs
  try { [spawnCmd, spawnArgs] = hostCmd(bin, NVIDIA_QUERY) }
  catch (e) { return { cmd: bin, code: 'error', stdout: '', stderr: String(e.message || e) } }
  const r = spawnSync(spawnCmd, spawnArgs, { timeout: 4000, encoding: 'utf8' })
  return {
    cmd: [spawnCmd, ...spawnArgs].join(' '),
    code: r.status == null ? 'none' : r.status,
    stdout: r.stdout || '',
    stderr: `${r.stderr || ''}${r.error ? ' ' + r.error.message : ''}`.trim()
  }
}

export function amdPoolFreeBytes(vramTotal = 0, vramUsed = 0, gttTotal = 0, gttUsed = 0) {
  const vram = Math.max(0, Number(vramTotal) - Number(vramUsed))
  const gtt = Math.max(0, Number(gttTotal) - Number(gttUsed))
  return Math.max(vram, gtt)
}

function drmClassDir() {
  return process.env.AIME_DRM_ROOT || '/sys/class/drm'
}

function readAmdVram() {
  let free = 0, totalBytes = 0, gttFree = 0, present = false, discrete = false
  let cards = []
  try { cards = fs.readdirSync(drmClassDir()).filter(n => /^card\d+$/.test(n)) } catch { return { free: 0, total: 0, gttFree: 0, present: false, discrete: false } }
  const read = p => { try { return Number(fs.readFileSync(p, 'utf8')) } catch { return 0 } }
  for (const card of cards) {
    const dev = path.join(drmClassDir(), card, 'device')
    const vramTotal = read(path.join(dev, 'mem_info_vram_total'))
    const vramUsed = read(path.join(dev, 'mem_info_vram_used'))
    const gttTotal = read(path.join(dev, 'mem_info_gtt_total'))
    const gttUsed = read(path.join(dev, 'mem_info_gtt_used'))
    if (vramTotal > 0) { present = true; discrete = true }
    else if (gttTotal > 0) present = true
    const vramFreeBytes = Math.max(0, vramTotal - vramUsed)
    const gttFreeBytes = Math.max(0, gttTotal - gttUsed)
    const pool = amdPoolFreeBytes(vramTotal, vramUsed, gttTotal, gttUsed)
    if (pool >= free) {
      free = pool
      totalBytes = vramFreeBytes >= gttFreeBytes ? vramTotal : gttTotal
    }
    gttFree = Math.max(gttFree, gttFreeBytes)
  }
  return { free, total: totalBytes, gttFree, present, discrete }
}

export function memInfo() {
  let avail = 0, total = 0
  try { const t = fs.readFileSync('/proc/meminfo', 'utf8'); avail = +t.match(/MemAvailable:\s+(\d+)/)[1] / 1048576; total = +t.match(/MemTotal:\s+(\d+)/)[1] / 1048576 } catch { /* non-linux */ }
  let vramFree = 0, vramTotal = 0, gpuKind = 'none'
  let ran = null
  const nvCard = hasNvidiaCard()
  if (nvCard && Date.now() >= nvidiaSkipUntil) try {
    // Inside Flatpak the host GPU tool is not on PATH, and its flags must not be parsed by flatpak-spawn.
    ran = runHostNvidia('nvidia-smi')
    const rows = parseNvidiaMem(ran.stdout)
    if (!rows.length) {
      const again = runHostNvidia('/usr/bin/nvidia-smi')
      const more = parseNvidiaMem(again.stdout)
      ran = { cmd: ran.cmd + ' || ' + again.cmd, code: more.length ? again.code : ran.code, stdout: (ran.stdout || again.stdout), stderr: [ran.stderr, again.stderr].filter(Boolean).join(' | ') }
      if (more.length) rows.push(...more)
    }
    if (rows.length) {
      vramFree = Math.max(...rows.map(row => row.free)) / 1024
      const totals = rows.map(row => row.total).filter(Boolean)
      if (totals.length) vramTotal = Math.max(...totals) / 1024
      gpuKind = 'nvidia'
    }
  } catch (e) {
    ran = { cmd: 'nvidia-smi ' + NVIDIA_QUERY.join(' '), code: 'error', stdout: '', stderr: String(e.message || e) }
  }
  if (nvCard && gpuKind === 'none') {
    if (ran) nvidiaSkipUntil = Date.now() + 600000
    const g = procNvidiaGpus()[0]          // 2.0.1: driver loaded but no nvidia-smi (the Rig): use the card model
    if (g && g.vramGB) { vramTotal = g.vramGB; vramFree = Math.max(0, g.vramGB - 0.6); gpuKind = 'nvidia' }
  }
  const amd = readAmdVram()
  if (gpuKind === 'none' && amd.discrete) gpuKind = 'amd'
  else if (gpuKind === 'none' && amd.present) gpuKind = 'apu'
  // AMD APUs and some AMD cards expose the usable pool as GTT. Dedicated VRAM is then 0.
  if (!vramFree && amd.free) {
    vramFree = amd.free / (1024 ** 3)
    if (!vramTotal && amd.total) vramTotal = amd.total / (1024 ** 3)
  }
  const gttFreeGB = +(amd.gttFree / (1024 ** 3)).toFixed(1)
  const miss = !vramFree
  const line = `vram: flatpak=${inFlatpak() ? 1 : 0} cmd=${ran ? ran.cmd : 'nvidia-smi'} exit=${ran ? ran.code : 'error'} stderr=${(ran && ran.stderr || '-').slice(0, 300)} stdout=${(ran && ran.stdout || '-').trim().slice(0, 200)} vramFreeGB=${(Math.round(vramFree * 2) / 2).toFixed(1)}`
  vramLog(line, { miss })
  return { ramAvailGB: +avail.toFixed(1), ramTotalGB: +total.toFixed(1), vramFreeGB: +vramFree.toFixed(1), vramTotalGB: +vramTotal.toFixed(1), gttFreeGB, gpu: gpuKind !== 'none', gpuKind }
}
export function cpuOnlyNoSwap(mem, swap) {
  if (swap?.present || swap?.zram) return false
  if (mem?.gpuKind === 'nvidia' || mem?.gpuKind === 'amd') return false
  if (mem?.gpuKind === 'apu' || mem?.gpuKind === 'none') return true
  return !mem?.gpu
}
export function withinCpuClass(paramsB, sizeGB) {
  if (paramsB > 4.5) return false
  if (!paramsB && sizeGB > 3.5) return false
  return true
}
// Decide whether a local load is allowed. Others are unloaded only when the decision is yes.
export function loadDecision({ model, sizeGB = 0, paramsB = 0, mem, loaded = [], swap, marginGB = 2, limits = null, context = 0 }) {
  if (limits?.maxContext && context > limits.maxContext) {
    return { ok: false, unload: [], why: `${model} wants context ${context}, above the saved safe limit of ${limits.maxContext}` }
  }
  if (cpuOnlyNoSwap(mem, swap) && !withinCpuClass(paramsB, sizeGB)) {
    return { ok: false, unload: [], why: `${model} is above 4B. This machine is CPU-only with no swap, so only one 4B-class model is loaded.` }
  }
  if (limits?.maxVramFraction && mem?.vramTotalGB) {
    const cap = mem.vramTotalGB * limits.maxVramFraction
    mem = { ...mem, vramTotalGB: cap, vramFreeGB: Math.min(mem.vramFreeGB || 0, cap) }
  }
  const others = loaded.filter(m => m.name !== model)
  const reclaimGB = others.reduce((a, m) => a + (m.sizeGB || 0), 0)
  const held = others.reduce((a, m) => a + (m.sizeGB || 0), 0)
  const nodeMem = { ...mem, reclaimGB, vramHeldGB: held }
  let fit = sizeGB ? fits({ sizeGB, nodeMem }, { marginGB }) : { ok: true, why: 'size unknown' }
  if (!fit.ok && held > 0) {
    const alone = fits({ sizeGB, nodeMem: { ...nodeMem, vramHeldGB: 0 } }, { marginGB })
    if (alone.ok) return { ok: true, unload: others.map(m => m.name), why: `${alone.why}; the other model is unloaded first so both are not in VRAM` }
  }
  if (!fit.ok) return { ok: false, unload: [], why: `${model} does not fit (${fit.why}). Other loaded models were counted as freeable, and it still does not fit.` }
  return { ok: true, unload: others.map(m => m.name), why: fit.why }
}
// /proc/swaps lists zram and disk swap. Either one is enough; AIME never turns swap on.
export function swapInfo(text) {
  let body = text
  if (body == null) {
    try { body = fs.readFileSync('/proc/swaps', 'utf8') } catch { body = '' }
  }
  const rows = String(body).split('\n').slice(1).map(l => l.trim()).filter(Boolean)
  const zram = rows.some(l => /^\/dev\/zram\d+\b/.test(l))
  return { present: rows.length > 0, zram }
}
// A big model, or one that does not fit, with neither zram nor swap.
export function zramHintFor({ sizeGB = 0, fitOk = true, swap } = {}) {
  if (!swap || swap.present || swap.zram) return false
  return sizeGB >= 8 || fitOk === false
}
export async function loadedModels(ollamaBase) {
  try { const r = await (await fetch(ollamaBase + '/api/ps', { signal: AbortSignal.timeout(2000) })).json(); return (r.models || []).map(m => ({ name: m.name, sizeGB: m.size / 1e9 })) } catch { return [] }
}
export async function releaseModel(ollamaBase, name) {
  if (!name) return
  try {
    await fetch(ollamaBase + '/api/generate', { method: 'POST', body: JSON.stringify({ model: name, keep_alive: 0 }), signal: AbortSignal.timeout(5000) })
  } catch { /* the request is already gone */ }
}
export async function unloadOthers(ollamaBase, keep, { timeoutMs = 0, sleep } = {}) {
  const pause = sleep || (ms => new Promise(r => setTimeout(r, ms)))
  const deadline = Date.now() + Math.max(0, timeoutMs || 0)
  let loaded = await loadedModels(ollamaBase)
  while (loaded.some(m => modelKey(m.name) !== modelKey(keep) && generationInFlight(m.name)) && Date.now() < deadline) {
    await pause(20)
    loaded = await loadedModels(ollamaBase)
  }
  const out = []
  for (const m of loaded) {
    if (modelKey(m.name) === modelKey(keep) || generationInFlight(m.name)) continue
    try { await fetch(ollamaBase + '/api/generate', { method: 'POST', body: JSON.stringify({ model: m.name, keep_alive: 0 }), signal: AbortSignal.timeout(5000) }); out.push(m.name) } catch { /* ignore */ }
  }
  return out
}
// Large-context copy of an Ollama model (dsh needs >4K context). Same weights, no extra disk.
export async function ensureCtxVariant(ollamaBase, model, ctx = 16384) {
  try {
    const [name, tag = 'latest'] = String(model || '').split(':'); const variant = `${name.replace(/\//g, '-')}-aime:${tag}`
    const tags = await fetch(ollamaBase + '/api/tags', { signal: AbortSignal.timeout(5000) })
    if (!tags.ok) return model
    const have = ((await tags.json()).models || []).some(m => m.name === variant)
    if (!have) {
      const made = await fetch(ollamaBase + '/api/create', { method: 'POST', body: JSON.stringify({ model: variant, from: model, parameters: { num_ctx: ctx }, stream: false }), signal: AbortSignal.timeout(20000) })
      if (!made.ok) return model
    }
    return variant
  } catch { return model }
}

// ---------- discovery ----------
export async function candidates(cfg, router, peers) {
  const rc = cfg.router || {}; const out = []; const excl = new Set(userTable().exclude || [])
  const local = (await router.localModels()).filter(m => !m.provider.startsWith('peer:'))
  const mem = memInfo(); const loaded = await loadedModels(cfg.providers.ollama.baseURL.replace(/\/v1\/?$/, ''))
  const cpuCap = cpuOnlyNoSwap(mem, swapInfo()) ? Math.min(rc.maxParamsB || 4.5, 4.5) : rc.maxParamsB
  const reclaimGB = loaded.reduce((a, m) => a + m.sizeGB, 0)         // loaded models get unloaded before a switch
  const add = (m, node, nodeMem, viaPeer) => {
    if (EMBED.test(m.model) || AIME_VARIANT.test(m.model) || excl.has(m.model) || isVisionOnly(m)) return
    if (m.capabilities && !m.capabilities.includes('completion') && !m.capabilities.includes('tools')) return
    const pr = profile(m); if (cpuCap && pr.paramsB > cpuCap && !viaPeer) return
    out.push({ provider: m.provider, model: m.model, node, sizeGB: m.size ? m.size / 1e9 : 0, ...pr, nodeMem, remote: !!viaPeer })
  }
  for (const m of local) add(m, cfg.nodeName, { ...mem, reclaimGB }, false)
  for (const p of peers.list()) for (const m of p.models || []) add({ ...m, provider: `peer:${p.name}` }, p.name, { ramAvailGB: p.ramAvailGB ?? 0, vramFreeGB: p.vramFreeGB ?? 0, reclaimGB: p.reclaimGB ?? 0 }, true)
  return out
}

// need = weights (+10%) + KV cache for a 16K context; margin stays free for the OS and desktop apps.
export function fits(c, rc = {}) {
  if (!c.sizeGB) return { ok: true, why: 'remote/unknown size' }
  const margin = rc.marginGB ?? 3, kv = rc.kvGB ?? 1.5, need = +(c.sizeGB * 1.1 + kv).toFixed(1)
  const m = c.nodeMem || {}
  const held = Number(m.vramHeldGB) || 0
  const vramTotal = Number(m.vramTotalGB) || ((Number(m.vramFreeGB) || 0) + held)
  if (held > 0 && vramTotal) {
    const room = vramHolds(vramTotal, [need, held], 2)
    if (!room.ok) return { ok: false, need, why: `needs ${need} GB plus ${held} GB already on the GPU; ${vramTotal} GB VRAM cannot hold both with 2 GB headroom` }
  }
  if (!held && m.vramFreeGB && need <= m.vramFreeGB - 0.5) return { ok: true, need, why: `fits in ${m.vramFreeGB} GB VRAM` }
  if (held && vramHolds(vramTotal, [need, held], 2).ok) return { ok: true, need, why: `fits beside ${held} GB already on the GPU` }
  const avail = +(m.ramAvailGB + (m.reclaimGB || 0)).toFixed(1)
  return need + margin <= avail ? { ok: true, need, why: `needs ${need} GB, ${avail} GB free (+${margin} GB safety margin)` }
    : { ok: false, need, why: `needs ${need} GB + ${margin} GB margin, only ${avail} GB free` }
}

// ---------- task classification + selection ----------
const HARD = /\b(refactor|architecture|multi-?file|entire|whole (app|site|project|repo)|clone|replicate|recreate|rebuild|reverse|from scratch|from a reference|screenshot|complex|algorithm|concurren|race condition|security|optimi[sz]e|migrate|rewrite|framework)\b/i
export function classify(task, conversational) {
  if (conversational) return { type: 'chat', hard: false }
  return { type: 'code', hard: HARD.test(task) || task.length > 500 }
}

export function choose(cands, cls, rc = {}, { preferNot = [], minStrength = 0 } = {}) {
  const local = rc.localBonus ?? 1.0
  const ok = cands.map(c => ({ ...c, fit: fits(c, rc) })).filter(c => c.fit.ok && !preferNot.includes(`${c.provider}/${c.model}`))
  const skipped = cands.map(c => ({ c, fit: fits(c, rc) })).filter(x => !x.fit.ok)
  if (!ok.length) return { pick: null, skipped, reason: 'no installed model fits in free memory' }
  const eff = c => c.strength + (c.remote ? 0 : local)
  let pick, why
  if (cls.type === 'chat') {                                   // fast and small, and not a reasoning model
    const floor = Math.max(1.2, minStrength || 0)
    const quiet = c => c.caps.chat && !c.caps.reason
    const bySize = list => list.sort((a, b) => a.paramsB - b.paramsB || b.strength - a.strength)
    const pool = ok.filter(c => quiet(c) && c.strength >= floor)
    pick = pool.length ? bySize(pool)[0] : null
    if (!pick) {
      for (const name of ['llama3.2:3b', 'llama3.1:8b']) {
        pick = ok.find(c => c.model === name && !c.caps.reason)
        if (pick) break
      }
    }
    if (!pick) {
      const any = ok.filter(quiet)
      pick = any.length ? bySize(any)[0] : null
    }
    if (!pick) return { pick: null, skipped, reason: 'no non-reasoning chat model is installed', stronger: [], ranked: ok }
    why = 'conversation → fast small chat model'
  } else {
    const pool = ok.filter(c => c.caps.tools && c.strength >= minStrength); const base = pool.length ? pool : ok
    const score = c => eff(c) * (c.caps.code ? 1.2 : 1) * (cls.hard && c.caps.reason ? 1.1 : 1)
    const ranked = base.sort((a, b) => score(b) - score(a)); const best = ranked[0]
    if (cls.hard) { pick = best; why = 'hard coding task → strongest model that fits' }
    else {                                                     // normal edit: smallest/fastest model that is good enough (strength >= 3 ~ a 7B coder)
      const good = ranked.filter(c => c.strength >= (rc.normalMinStrength ?? 3))
      const prefName = rc.preferCoder ?? 'qwen3:14b'      // 2.0.1: main coder when it fits (local first, then a peer)
      const pref = prefName ? ranked.filter(c => c.model === prefName && c.caps.tools).sort((a, b) => (a.remote ? 1 : 0) - (b.remote ? 1 : 0))[0] : null
      if (pref) { pick = pref; why = `coding task → preferred coder ${pref.model} fits` }
      else {
        pick = good.length ? good.sort((a, b) => (a.sizeGB || 99) - (b.sizeGB || 99) || b.strength - a.strength)[0] : best
        why = pick === best ? 'coding task → best coder that fits' : 'coding task → fastest model that is good enough'
      }
    }
  }
  const stronger = ok.filter(c => c.strength > pick.strength * 1.15 && c.caps.tools).sort((a, b) => a.strength - b.strength)
  return { pick, why, stronger, skipped, ranked: ok }
}

// The heavy coding step and the model that writes the code have to name the same machine.
// Choosing the smallest good-enough tag can land on a peer even when this machine has that model.
export function primaryForCodeStep(chain, codeNode, localName, candidates = []) {
  if (!Array.isArray(chain) || !chain[0] || !codeNode) return chain
  const onNode = candidates.filter(c => c && c.node === codeNode)
  const installed = codeNode === localName
    ? onNode.filter(c => !c.remote && !String(c.provider || '').startsWith('peer:'))
    : onNode
  const same = installed.find(c => c.model === chain[0].model)
  let pick = same || null
  if (!pick && installed.length) {
    const fitting = installed.filter(c => (c.fit ? c.fit.ok : fits(c).ok))
    pick = choose(fitting.length ? fitting : installed, { type: 'code', hard: false }).pick || null
  }
  if (!pick) {
    if (codeNode === localName) return chain
    return [{ ...chain[0], provider: `peer:${codeNode}`, node: codeNode }, ...chain.slice(1)]
  }
  const remote = codeNode !== localName
  const provider = remote ? `peer:${codeNode}` : (String(pick.provider || 'ollama').startsWith('peer:') ? 'ollama' : (pick.provider || 'ollama'))
  return [{ ...chain[0], model: pick.model, provider, node: codeNode, strength: pick.strength ?? chain[0].strength }, ...chain.slice(1)]
}

export function retargetPrimaryLine(lines, entry) {
  if (!entry?.model || !entry?.node || !Array.isArray(lines)) return lines
  const remote = String(entry.provider || '').startsWith('peer:')
  const where = `on ${entry.node}${remote ? ' (LAN peer)' : ''}`
  let done = false
  return lines.map(line => {
    if (done || !/^\d+\. primary:/.test(line)) return line
    done = true
    const next = line.replace(/\*\*[^*]+\*\*/, `**${entry.model}**`)
    return / on \S+/.test(next) ? next.replace(/ on \S+(?: \(LAN peer\))?/, ` ${where}`) : next
  })
}

export function describe(d, cls) {
  if (!d.pick) return `🧭 Router: ${d.reason}${d.skipped?.length ? ' (' + d.skipped.map(s => `${s.c.model}: ${s.fit.why}`).join('; ') + ')' : ''}`
  const p = d.pick, sk = d.skipped?.length ? `; skipped ${d.skipped.map(s => `${s.c.model} (${s.fit.why})`).join(', ')}` : ''
  return `🧭 Router picked **${p.provider === 'ollama' ? '' : p.provider + '/'}${p.model}** on ${p.node} — ${d.why} [${cls.type}${cls.hard ? ', hard' : ''}; strength ${p.strength}; ${p.fit.why}${sk}]`
}
