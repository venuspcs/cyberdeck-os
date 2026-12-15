// Search the job-plan catalog (Ollama library cache plus the bundled list) and a cached Hugging Face GGUF list.
// Nothing here downloads a model. A pull happens only after the caller has a confirm flag.
import fs from 'node:fs'
import path from 'node:path'
import { DATA_DIR } from './config.mjs'
import { fits, profile } from './models.mjs'

export const HF_CACHE = path.join(DATA_DIR, 'hf-gguf.json')

export function quantFromFilename(name) {
  const base = String(name || '').replace(/\.gguf$/i, '')
  const m = base.match(/(?:^|[._-])((?:IQ|Q)\d[A-Za-z0-9._-]*|F16|F32|BF16)$/i)
  return m ? m[1] : ''
}

// 2.9.2: names that count as uncensored / abliterated for the Unfiltered Models filter.
export const UNFILTERED_RE = /abliterat|uncensor|unalign|unfilter|dolphin|neuraldaredevil|daredevil|lexi|heretic|mag-?mell|wizard-?vicuna|nous-?hermes|hermes-?[0-9]|openhermes|nsfw|unhinged|wizardlm-uncensored|everythinglm/i

// Preferred GGUF quants for an 8 GB card (small enough, still usable).
const PREFER_QUANT = [/Q4_K_M/i, /Q4_0\b/i, /Q4_K_S/i, /\bQ4\b/i, /Q5_K_M/i, /Q3_K_M/i]
export function pickPreferredGguf(files) {
  const list = (files || []).map(String).filter(n => /\.gguf$/i.test(n))
  for (const re of PREFER_QUANT) {
    const hit = list.find(n => re.test(n) && !/F16|F32|BF16|Q8_0|Q6_K/i.test(n))
    if (hit) return hit
  }
  return list.find(n => !/F16|F32|BF16/i.test(n)) || list[0] || ''
}

// Estimate GB from a "...7B..." / "...8B..." name at Q4 (~0.55–0.6 GB/B).
export function estimateSizeGB(id, quant) {
  const m = String(id || '').match(/(?:^|[^0-9])(\d{1,3})(?:\.\d+)?[Bb](?:[^a-z]|$)/)
  if (!m) return 0
  const params = Number(m[1])
  if (!params || params > 200) return 0
  const q = String(quant || 'Q4_K_M').toUpperCase()
  let k = 0.6
  if (/Q2|IQ2/.test(q)) k = 0.35
  else if (/Q3|IQ3/.test(q)) k = 0.45
  else if (/Q4|IQ4/.test(q)) k = 0.58
  else if (/Q5|IQ5/.test(q)) k = 0.7
  else if (/Q6|IQ6/.test(q)) k = 0.8
  else if (/Q8/.test(q)) k = 1.0
  else if (/F16|BF16/.test(q)) k = 2.0
  else if (/F32/.test(q)) k = 4.0
  return +(params * k).toFixed(1)
}

// HF search terms when Unfiltered is on (empty user query). Targeted, not a raw "gguf" dump.
export function hfUnfilteredTerms() {
  return ['dolphin3', 'dolphin 3.0 llama3.1 8b', 'NeuralDaredevil abliterated', 'Lexi-Uncensored', 'abliterated 8B GGUF', 'dolphin uncensored']
}

function matchesTask(task, tags, pr) {
  const t = String(task || '').trim().toLowerCase()
  if (!t || t === 'any') return true
  const has = name => (tags || []).includes(name)
  // A tools tag is not a category. Code means a code tag or a coding-tuned model name.
  if (t === 'code') return has('code') || !!pr.caps.code
  if (t === 'chat') return has('chat') || !!pr.caps.chat
  if (t === 'reason') return has('reason') || !!pr.caps.reason
  if (t === 'vision') return has('vision')
  return has(t)
}

export function rowsFromCatalog(entries, { query = '', task = '', onlyFit = false, maxGB = 0, nodeMem = null, rc = {} } = {}) {
  const q = String(query || '').trim().toLowerCase()
  const qs = q.replace(/[\s_-]+/g, '')
  const limit = Number(maxGB) || 0
  const out = []
  const seen = new Set()
  for (const e of entries || []) {
    const blob = `${e.name || ''} ${e.desc || ''} ${(e.tags || []).join(' ')}`.toLowerCase()
    if (q && !blob.includes(q) && !blob.replace(/[\s_-]+/g, '').includes(qs) && !q.split(/\s+/).every(w => blob.includes(w))) continue
    for (const size of e.sizes || []) {
      const [tag, paramsB, sizeGB] = size
      const model = e.source === 'huggingface' ? (tag && !/^gguf$/i.test(tag) ? `${e.name}:${tag}` : String(e.name)) : `${e.name}:${tag}`
      if (seen.has(model)) continue
      const tags = e.tags || []
      const pr = profile({ model, params: `${paramsB}B`, capabilities: tags.includes('tools') ? ['completion', 'tools'] : ['completion'] })
      if (!matchesTask(task, tags, pr)) continue
      if (limit && (Number(sizeGB) || 0) > limit) continue
      // 2.9.2: unknown size is NOT treated as a fit (was: ok with 'remote/unknown size', which let giant HF dumps pass "Only models that fit")
      const gb = Number(sizeGB) || 0
      const fit = !gb ? { ok: false, why: 'size unknown — prefer a Q4_K_M / Q4 under ~5 GB for an 8 GB card' }
        : nodeMem ? fits({ sizeGB: gb, nodeMem }, rc) : { ok: true, why: 'size only' }
      if (onlyFit && !fit.ok) continue
      seen.add(model)
      out.push({
        model,
        sizeGB: Number(sizeGB) || 0,
        paramsB: Number(paramsB) || 0,
        quant: e.quant || (e.source === 'huggingface' ? (tag || 'GGUF') : 'Q4_K_M'),
        license: e.license || 'see the model card',
        fit: !!fit.ok,
        why: fit.why,
        source: e.source || 'ollama',
      })
    }
  }
  return out
}

export function discoverResult(entries, opts = {}) {
  const rows = rowsFromCatalog(entries, opts)
  // 2.9.2: fitting models first, then smaller (installable on 8 GB cards), unknown size last
  rows.sort((a, b) => {
    const af = a.fit ? 1 : 0, bf = b.fit ? 1 : 0
    if (bf !== af) return bf - af
    const as = Number(a.sizeGB) || 0, bs = Number(b.sizeGB) || 0
    const au = as > 0 ? as : 1e9, bu = bs > 0 ? bs : 1e9
    return au - bu || String(a.model).localeCompare(String(b.model))
  })
  return { rows: rows.slice(0, 80), count: rows.length }
}

// Words to send to the Hugging Face search. "qwen 4" also tries "qwen4"; an owner/repo id is looked up directly.
export function hfSearchTerms(query) {
  const q = String(query || '').trim()
  if (!q) return ['gguf']
  const out = [q]
  const joined = q.replace(/\s+/g, '')
  if (joined !== q) out.push(joined)
  return [...new Set(out)]
}
export function hfRepoId(query) {
  const m = String(query || '').trim().match(/^(?:https?:\/\/huggingface\.co\/|hf\.co\/)?([\w.-]+\/[\w.-]+?)(?::[\w.-]+)?\/?$/)
  return m ? m[1] : ''
}

export function parseHfModels(payload) {
  const out = []
  for (const m of Array.isArray(payload) ? payload : []) {
    const files = (m.siblings || []).map(f => f.rfilename || '').filter(n => /\.gguf$/i.test(n))
    const tagged = (m.tags || []).includes('gguf') || m.library_name === 'gguf'
    const listed = Array.isArray(m.siblings) && m.siblings.length > 0
    if (!files.length && !m.gguf && (listed || !tagged)) continue
    const id = String(m.id || '')
    const preferred = pickPreferredGguf(files)
    const quant = quantFromFilename(preferred) || files.map(quantFromFilename).find(Boolean) || 'GGUF'
    // Prefer real byte size: gguf.total, usedStorage, else estimate from name+quant (so fit ranking works)
    const bytes = Number(m.gguf?.total || m.usedStorage || 0)
    let sizeGB = bytes ? +(bytes / 1e9).toFixed(1) : 0
    // usedStorage is often the whole repo (all quants). If many GGUF files, prefer an estimate for the chosen quant.
    if (files.length > 3 && sizeGB > 12) sizeGB = 0
    if (!sizeGB) sizeGB = estimateSizeGB(id, quant)
    // Skip giant full-precision dumps when we can tell
    if (/F16|F32|BF16/i.test(quant) && sizeGB >= 14) {
      // still list, but size stays honest so fit=false on 8 GB cards
    }
    const tags = ['chat']
    if (/code/i.test(id)) tags.push('code', 'tools')
    if (/vision|vl|llava/i.test(id) || /image/i.test(m.pipeline_tag || '')) tags.push('vision')
    if (UNFILTERED_RE.test(id)) tags.push('uncensored')
    const paramsB = Math.max(0.5, +(sizeGB / 0.6).toFixed(1))
    out.push({
      name: id,
      desc: `${m.pipeline_tag || 'model'} GGUF${preferred ? ' · prefer ' + quant : ''}`,
      tags,
      sizes: [[quant, paramsB, sizeGB]],
      source: 'huggingface',
      quant,
      license: m.cardData?.license || m.license || 'see the model card',
    })
  }
  return out
}

export function readHfCache(file = HF_CACHE) {
  try { return JSON.parse(fs.readFileSync(file, 'utf8')) } catch { return [] }
}

export function writeHfCache(entries, file = HF_CACHE) {
  fs.mkdirSync(path.dirname(file), { recursive: true })
  fs.writeFileSync(file, JSON.stringify(entries))
}

const MODEL_NAME = /^[\w./:-]+$/
export function pullAllowed(model, confirm) {
  return confirm === true && MODEL_NAME.test(String(model || ''))
}

export function formatPullLine(obj) {
  if (!obj || typeof obj !== 'object') return ''
  if (obj.error) return 'error: ' + obj.error
  const total = Number(obj.total) || 0
  const done = Number(obj.completed) || 0
  const pct = total > 0 ? ` ${Math.min(100, Math.round((100 * done) / total))}%` : ''
  const status = String(obj.status || '')
  if (!status && !pct) return ''
  return `${status}${pct}`.trim()
}

export function notePullLine(state, line) {
  const next = { model: state?.model || '', lines: [...(state?.lines || [])], done: !!state?.done, error: state?.error || '' }
  let obj = line
  if (typeof line === 'string') {
    try { obj = JSON.parse(line) } catch { obj = { status: line } }
  }
  const text = formatPullLine(obj)
  if (text) next.lines.push(text)
  if (next.lines.length > 400) next.lines = next.lines.slice(-400)
  if (obj && obj.error) {
    next.error = String(obj.error)
    next.done = true
  }
  return next
}

export function removalPlan(model, confirm, dataDir) {
  if (confirm !== true) return { ok: false, error: 'confirm the removal first' }
  const name = String(model || '').trim()
  if (name.toLowerCase().endsWith('.gguf')) {
    const root = dataDir ? path.resolve(dataDir) : ''
    const file = path.resolve(name)
    if (!root || (file !== root && !file.startsWith(root + path.sep))) return { ok: false, error: 'refusing to delete that file' }
    return { ok: true, kind: 'gguf', path: file }
  }
  if (name.startsWith('/') || name.includes('..') || !MODEL_NAME.test(name)) return { ok: false, error: 'bad model name' }
  return { ok: true, kind: 'ollama', model: name }
}
