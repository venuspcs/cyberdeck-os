// 2.6.0: deep research. Gathers sources from the offline library (keyword + meaning search, note excerpts, ZIM
// articles read directly) and, when the web is reachable, a SearXNG instance; then asks the local model for a
// cited answer. Every claim must point at a numbered source; sources are returned with the answer.
export function wantsResearch(text) { return /^\s*\/research\b/i.test(String(text || '')) }
export function researchQuestion(text) { return String(text || '').replace(/^\s*\/research\b:?\s*/i, '').trim() }
export async function webSearch(searxURL, q, { limit = 5, fetchImpl = fetch, timeout = 6000 } = {}) {
  if (!searxURL) return []
  try {
    const r = await fetchImpl(searxURL.replace(/\/$/, '') + '/search?format=json&q=' + encodeURIComponent(q), { signal: AbortSignal.timeout(timeout) })
    if (!r.ok) return []
    const j = await r.json(); return (j.results || []).slice(0, limit).map(x => ({ kind: 'web', title: x.title || x.url, where: x.url, text: String(x.content || '').slice(0, 500) }))
  } catch { return [] }
}
// 2.7.0: web research without SearXNG: DuckDuckGo's plain HTML results page (no account, no API key).
export function parseDdg(html) {
  const out = []
  const parts = String(html || '').split(/(?=<a[^>]*class="result__a")/)
  for (const chunk of parts) {
    const a = chunk.match(/^<a[^>]*class="result__a"[^>]*href="([^"]+)"[^>]*>([\s\S]*?)<\/a>/); if (!a) continue
    const sn = chunk.match(/class="result__snippet"[^>]*>([\s\S]*?)<\/(?:a|div|td)>/); const m = [a[0], a[1], a[2], sn ? sn[1] : '']
    let u = m[1].replace(/&amp;/g, '&'); const q = u.match(/[?&]uddg=([^&]+)/); if (q) u = decodeURIComponent(q[1]); if (u.startsWith('//')) u = 'https:' + u
    if (!/^https?:\/\//.test(u) || /duckduckgo\.com\/y\.js/.test(u)) continue
    const clean = s => String(s || '').replace(/<[^>]+>/g, '').replace(/&amp;/g, '&').replace(/&#x27;|&#39;/g, "'").replace(/&quot;/g, '"').replace(/\s+/g, ' ').trim()
    out.push({ kind: 'web', title: clean(m[2]), where: u, text: clean(m[3]).slice(0, 500) })
  }
  return out
}
export async function ddgSearch(q, { limit = 5, fetchImpl = fetch, timeout = 8000 } = {}) {
  try {
    const r = await fetchImpl('https://html.duckduckgo.com/html/?q=' + encodeURIComponent(q), { headers: { 'user-agent': 'Mozilla/5.0 (X11; Linux x86_64) AIME research' }, signal: AbortSignal.timeout(timeout) })
    if (!r.ok) return []
    return parseDdg(await r.text()).slice(0, limit)
  } catch { return [] }
}
export async function webResearch(q, { searxURL, limit = 5, fetchImpl = fetch } = {}) {
  const s = await webSearch(searxURL, q, { limit, fetchImpl }); return s.length ? s : ddgSearch(q, { limit, fetchImpl })
}

export function buildPrompt(question, sources) {
  const list = sources.map((s, i) => '[' + (i + 1) + '] (' + s.kind + ') ' + s.title + ' - ' + s.where + (s.text ? '\n' + s.text : '')).join('\n\n')
  return { system: 'You are AIME doing research. Answer only from the numbered sources below. Cite them like [1] or [2][3] after each claim. If the sources do not answer the question, say what is missing. End with a short "Sources" list of the numbers you used.\n\nSources:\n' + (list || '(none found)'),
    user: question }
}
export function usedSources(answer, sources) { const used = new Set([...String(answer || '').matchAll(/\[(\d+)\]/g)].map(m => +m[1])); return sources.map((s, i) => ({ n: i + 1, ...s, cited: used.has(i + 1) })) }
