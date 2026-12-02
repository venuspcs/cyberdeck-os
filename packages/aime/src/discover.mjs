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

export function rowsFromCatalog(entries, { query = '', task = '', onlyFit = false, nodeMem = null, rc = {} } = {}) {
  const q = String(query || '').trim().toLowerCase()
  const out = []
  const seen = new Set()
  for (const e of entries || []) {
    const blob = `${e.name || ''} ${e.desc || ''} ${(e.tags || []).join(' ')}`.toLowerCase()
    if (q && !blob.includes(q)) continue
    for (const size of e.sizes || []) {
      const [tag, paramsB, sizeGB] = size
      const model = e.source === 'huggingface' ? String(e.name) : `${e.name}:${tag}`
      if (seen.has(model)) continue
      const tags = e.tags || []
      const pr = profile({ model, params: `${paramsB}B`, capabilities: tags.includes('tools') ? ['completion', 'tools'] : ['completion'] })
      if (task === 'code' && !pr.caps.code && !tags.includes('code') && !tags.includes('tools')) continue
      if (task === 'chat' && !tags.includes('chat') && !pr.caps.chat) continue
      if (task === 'reason' && !pr.caps.reason && !tags.includes('reason')) continue
      if (task === 'vision' && !tags.includes('vision')) continue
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

export function parseHfModels(payload) {
  const out = []
  for (const m of Array.isArray(payload) ? payload : []) {
    const files = (m.siblings || []).map(f => f.rfilename || '').filter(n => /\.gguf$/i.test(n))
    if (!files.length && !m.gguf) continue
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
