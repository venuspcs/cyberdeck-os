// 2.6.0: meaning-based library search. A small local embedding model (default all-minilm, about 46 MB, through
// Ollama) turns titles and note excerpts into vectors stored on disk; search ranks by cosine similarity and mixes in
// the keyword score. Without the model, AIME falls back to keyword search and says so.
import fs from 'node:fs'; import path from 'node:path'
export const DEFAULT_EMBED_MODEL = 'all-minilm'
export function docText(it, snippetFn, bookFn) { const s = it.k === 'kb' && snippetFn ? snippetFn(it.p) : (it.k === 'ebook' && bookFn ? bookFn(it.p) : ''); return (it.t + ' ' + path.basename(path.dirname(it.p)) + ' ' + it.k + (s ? ' ' + s : '')).slice(0, 600) }
export async function embedTexts(base, model, texts, { fetchImpl = fetch, batch = 64 } = {}) {
  const out = []
  for (let i = 0; i < texts.length; i += batch) {
    const r = await fetchImpl(base.replace(/\/$/, '') + '/api/embed', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ model, input: texts.slice(i, i + batch) }), signal: AbortSignal.timeout(120000) })
    if (!r.ok) throw new Error('embedding model ' + model + ' is not available (HTTP ' + r.status + '). Pull it in Local AI.')
    const j = await r.json(); out.push(...(j.embeddings || []))
  }
  return out
}
export function norm(v) { let s = 0; for (const x of v) s += x * x; s = Math.sqrt(s) || 1; return v.map(x => x / s) }
export function cosine(a, b) { let s = 0; for (let i = 0; i < a.length; i++) s += a[i] * b[i]; return s }
export async function buildVectors(index, { base, model = DEFAULT_EMBED_MODEL, snippetFn, bookFn, prev = null, limit = 20000, fetchImpl } = {}) {
  const items = (index?.items || []).slice(0, limit); const keep = new Map((prev?.model === model && prev?.v === 2 ? prev.rows : []).map(r => [r.p + '|' + r.m, r]))
  const todo = items.filter(it => !keep.has(it.p + '|' + it.m))
  const vecs = todo.length ? await embedTexts(base, model, todo.map(it => docText(it, snippetFn, bookFn)), { fetchImpl }) : []
  const rows = items.map(it => keep.get(it.p + '|' + it.m)).filter(Boolean)
  todo.forEach((it, i) => rows.push({ p: it.p, m: it.m, v: norm(vecs[i]).map(x => +x.toFixed(4)) }))
  return { v: 2, model, builtAt: Date.now(), rows, added: todo.length }
}
export async function semanticSearch(index, vectors, q, { base, model, limit = 20, keyword = [], fetchImpl } = {}) {
  if (!vectors?.rows?.length) return { mode: 'keyword', results: keyword.slice(0, limit) }
  const [qv] = await embedTexts(base, model || vectors.model, [q], { fetchImpl }); const nq = norm(qv)
  const byPath = new Map((index?.items || []).map(it => [it.p, it])); const kw = new Map(keyword.map((k, i) => [k.p, 1 - i / Math.max(1, keyword.length)]))
  const scored = vectors.rows.map(r => ({ it: byPath.get(r.p), s: cosine(nq, r.v) + 0.3 * (kw.get(r.p) || 0) })).filter(x => x.it)
  scored.sort((a, b) => b.s - a.s)
  return { mode: 'meaning', results: scored.slice(0, limit).map(x => ({ ...x.it, score: +x.s.toFixed(3) })) }
}
export function loadVectors(f) { try { return JSON.parse(fs.readFileSync(f, 'utf8')) } catch { return null } }
export function saveVectors(f, v) { fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f + '.tmp', JSON.stringify(v)); fs.renameSync(f + '.tmp', f) }
