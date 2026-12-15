// 2.7.0: Nomad downloads inside AIME. Searches the Kiwix catalog (ZIM libraries) and downloads the chosen file
// into the user's AIME Library folder after they confirm. HTTPS only, official Kiwix hosts only, size shown first.
import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os'
export const CATALOG = 'https://library.kiwix.org/catalog/v2/entries'
export const ALLOWED_HOSTS = ['download.kiwix.org', 'library.kiwix.org', 'mirror.download.kiwix.org', 'lb.download.kiwix.org']
export function libraryDir(cfg) { return cfg?.library?.downloadDir || path.join(process.env.AIME_DATA_DIR || path.join(os.homedir(), '.local', 'share', 'aime'), 'library') }   // 2.8.0: never ~/AIME-Library by default
export function parseOpds(xml) {
  const out = []
  for (const m of String(xml || '').matchAll(/<entry>([\s\S]*?)<\/entry>/g)) {
    const e = m[1], g = t => ((e.match(new RegExp('<' + t + '[^>]*>([\\s\\S]*?)</' + t + '>')) || [])[1] || '').trim()
    const acq = e.match(/<link[^>]*type="application\/x-zim"[^>]*>/)?.[0] || ''
    const href = (acq.match(/href="([^"]+)"/) || [])[1] || '', len = +((acq.match(/length="(\d+)"/) || [])[1] || 0)
    out.push({ title: g('title'), name: g('name'), summary: g('summary'), language: g('language'), articles: +g('articleCount') || 0, sizeBytes: len, url: href.replace(/\.meta4$/, '') })
  }
  return out.filter(x => x.url)
}
export async function searchCatalog(q, { count = 20, fetchImpl = fetch, lang = 'eng' } = {}) {
  const u = CATALOG + '?count=' + count + (lang ? '&lang=' + lang : '') + (q ? '&q=' + encodeURIComponent(q) : '')
  const r = await fetchImpl(u, { signal: AbortSignal.timeout(15000) }); if (!r.ok) throw new Error('Kiwix catalog HTTP ' + r.status)
  return parseOpds(await r.text())
}
export function allowedUrl(u) { try { const x = new URL(u); return x.protocol === 'https:' && ALLOWED_HOSTS.includes(x.hostname) && /\.zim$/.test(x.pathname) } catch { return false } }
export const downloads = new Map()
export async function download(url, dir, { fetchImpl = fetch, onDone } = {}) {
  if (!allowedUrl(url)) throw new Error('only https ZIM downloads from Kiwix are allowed')
  fs.mkdirSync(dir, { recursive: true })
  const file = path.join(dir, path.basename(new URL(url).pathname)), part = file + '.part'
  const st = { url, file, got: 0, total: 0, done: false, error: '' }; downloads.set(url, st)
  ;(async () => {
    try {
      const r = await fetchImpl(url, { redirect: 'follow' }); if (!r.ok) throw new Error('HTTP ' + r.status)
      st.total = +r.headers.get('content-length') || 0
      const out = fs.createWriteStream(part)
      for await (const chunk of r.body) { st.got += chunk.length; if (!out.write(chunk)) await new Promise(res => out.once('drain', res)) }
      await new Promise((res, rej) => out.end(e => e ? rej(e) : res())); fs.renameSync(part, file); st.done = true; onDone?.(file)
    } catch (e) { st.error = String(e?.message || e); try { fs.rmSync(part, { force: true }) } catch {} }
  })()
  return st
}
