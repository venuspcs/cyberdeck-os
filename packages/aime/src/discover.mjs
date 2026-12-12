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
      const model = e.source === 'huggingface' ? String(e.name) : `${e.name}:${tag}`
      if (seen.has(model)) continue
      const tags = e.tags || []
      const pr = profile({ model, params: `${paramsB}B`, capabilities: tags.includes('tools') ? ['completion', 'tools'] : ['completion'] })
      if (!matchesTask(task, tags, pr)) continue
      if (limit && (Number(sizeGB) || 0) > limit) continue
      const fit = nodeMem ? fits({ sizeGB: Number(sizeGB) || 0, nodeMem }, rc) : { ok: true, why: 'size only' }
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
    // 2.0: the plain search API sends no file list; trust the gguf tag then. A known file list with no .gguf is still skipped.
    const tagged = (m.tags || []).includes('gguf') || m.library_name === 'gguf'
    const listed = Array.isArray(m.siblings) && m.siblings.length > 0
    if (!files.length && !m.gguf && (listed || !tagged)) continue
    const bytes = Number(m.gguf?.total || m.usedStorage || 0)
    const sizeGB = bytes ? +(bytes / 1e9).toFixed(1) : 0
    const quant = files.map(quantFromFilename).find(Boolean) || 'GGUF'
    const id = String(m.id || '')
    const tags = ['chat']
    if (/code/i.test(id)) tags.push('code', 'tools')
    if (/vision|vl|llava/i.test(id) || /image/i.test(m.pipeline_tag || '')) tags.push('vision')
    out.push({
      name: id,
      desc: `${m.pipeline_tag || 'model'} GGUF`,
      tags,
      sizes: [[quant, Math.max(0.5, +(sizeGB / 0.6).toFixed(1)), sizeGB]],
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
