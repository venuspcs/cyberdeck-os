// Search the job-plan catalog (Ollama library cache plus the bundled list) and a cached Hugging Face GGUF list.
// Nothing here downloads a model. A pull happens only after the caller has a confirm flag.
import fs from 'node:fs'
import path from 'node:path'
import { DATA_DIR } from './config.mjs'
import { fits, profile } from './models.mjs'

export const HF_CACHE = path.join(DATA_DIR, 'hf-gguf.json')

export function rowsFromCatalog(entries, { query = '', task = '', nodeMem = null, rc = {} } = {}) {
  const q = String(query || '').trim().toLowerCase()
  const out = []
  for (const e of entries || []) {
    const blob = `${e.name || ''} ${e.desc || ''} ${(e.tags || []).join(' ')}`.toLowerCase()
    if (q && !blob.includes(q)) continue
    for (const size of e.sizes || []) {
      const [tag, paramsB, sizeGB] = size
      const model = e.source === 'huggingface' ? String(e.name) : `${e.name}:${tag}`
      const tags = e.tags || []
      const pr = profile({ model, params: `${paramsB}B`, capabilities: tags.includes('tools') ? ['completion', 'tools'] : ['completion'] })
      if (task === 'code' && !pr.caps.code && !tags.includes('code') && !tags.includes('tools')) continue
      if (task === 'chat' && !tags.includes('chat') && !pr.caps.chat) continue
      const fit = nodeMem ? fits({ sizeGB: Number(sizeGB) || 0, nodeMem }, rc) : { ok: true, why: 'size only' }
      out.push({
        model,
        sizeGB: Number(sizeGB) || 0,
        paramsB: Number(paramsB) || 0,
        quant: e.quant || 'Q4',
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
    const files = m.siblings || []
    const gguf = files.some(f => /\.gguf$/i.test(f.rfilename || '')) || !!m.gguf
    if (!gguf) continue
    const bytes = Number(m.gguf?.total || m.usedStorage || 0)
    const sizeGB = bytes ? +(bytes / 1e9).toFixed(1) : 0
    out.push({
      name: m.id,
      desc: `${m.pipeline_tag || 'model'} GGUF`,
      tags: ['chat'],
      sizes: [['gguf', Math.max(0.5, sizeGB / 0.6), sizeGB]],
      source: 'huggingface',
      quant: 'GGUF',
      license: m.cardData?.license || 'see the model card',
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
