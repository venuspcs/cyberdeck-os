// 2.5.0: Offline Library. Project Nomad's library inside AIME: music, video, ebooks, ZIMs (Kiwix),
// knowledge bases (notes, docs, PDFs) and maps. Read-only: AIME indexes and searches, it never edits or deletes.
import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os'

export const KINDS = {
  music: ['.mp3', '.flac', '.ogg', '.opus', '.m4a', '.wav', '.aac', '.wma'],
  video: ['.mp4', '.mkv', '.webm', '.avi', '.mov', '.m4v', '.mpg', '.mpeg'],
  ebook: ['.epub', '.mobi', '.azw3', '.fb2', '.cbz', '.cbr', '.djvu'],
  zim: ['.zim'],
  kb: ['.md', '.txt', '.pdf', '.html', '.htm', '.odt', '.docx', '.rst'],
  map: ['.pmtiles', '.mbtiles', '.pbf']
}
const EXT = new Map(Object.entries(KINDS).flatMap(([k, list]) => list.map(e => [e, k])))
// Folders that hold app data, not library items (Nomad's databases, caches, logs).
export const SKIP_DIRS = new Set(['logs', 'qdrant', 'mysql', 'redis', 'node_modules', 'cache', '.cache', 'filebrowser', 'homebox', 'stirling', 'kolibri', 'open-webui', 'ollama', 'lost+found', '__pycache__', '.git', '.Trash-1000', 'metadata'])
export const MAX_FILES = 200000
export const MAX_DEPTH = 10

export function kindOf(file) {
  const f = String(file).toLowerCase()
  if (f.endsWith('.osm.pbf')) return 'map'
  return EXT.get(path.extname(f)) || null
}

export function titleOf(file) {
  const base = path.basename(String(file)).replace(/\.osm\.pbf$/i, '').replace(/\.[^.]+$/, '')
  return base.replace(/[_]+/g, ' ').replace(/\s+-\s+|\s{2,}/g, ' - ').trim() || base
}

// Nomad keeps its library under /library/nomad/storage (zim, books, calibre, jellyfin, kb_uploads, maps, media).
export function defaultRoots(home = os.homedir(), exists = p => { try { return fs.statSync(p).isDirectory() } catch { return false } }) {
  const c = ['/library/nomad/storage', path.join(home, 'Music'), path.join(home, 'Videos'), path.join(home, 'Books'), path.join(home, 'Ebooks'), path.join(home, 'Documents'), path.join(home, 'zims'), path.join(home, '.local', 'share', 'kiwix')]
  return [...new Set(c)].filter(exists)
}

// 2.9.6: the same file must be listed once. A root picked through the file portal (/run/user/<uid>/doc/<id>/<name>)
// is mapped back to the real host folder when the sandbox can see it, symlink loops are never followed, and copies of
// one file (library/library, storage_backup, backup/Downloads/Kiwix) are merged into one entry.
const PORTAL_RE = /^\/run\/(?:user\/\d+|flatpak)\/doc\/[0-9a-f]+\/(.+)$/i
export function isPortalPath(p) { return PORTAL_RE.test(String(p || '')) }
function listing(dir) { try { return fs.readdirSync(dir).filter(n => !n.startsWith('.')).sort() } catch { return null } }
// Portal folder -> real host folder, only when the host path exists and lists exactly the same entries.
export function resolveRoot(root, { list = listing } = {}) {
  const m = PORTAL_RE.exec(String(root || '')); if (!m) return root
  const cand = '/' + m[1].replace(/^\/+/, '')
  const a = list(root), b = list(cand)
  if (a && b && a.length && a.length === b.length && a.every((n, i) => n === b[i])) return cand
  return root
}
// Lower = better. Prefer the main library/zim style folders, real host paths, shallow paths; avoid loops and backups.
export function rankPath(p) {
  const segs = String(p).split('/').filter(Boolean)
  let score = segs.length
  for (let i = 0; i < segs.length - 1; i++) {
    const s = segs[i].toLowerCase()
    if (s === 'storage_backup' || s === 'backup' || s === 'zim-old' || s === 'trash' || s.startsWith('.trash')) score += 100
    if (s === segs[i + 1].toLowerCase() && s === 'library') score += 50
  }
  if (isPortalPath(p)) score += 10
  return score
}
const rankItem = it => rankPath(it.p) + (it.sym ? 20 : 0)   // a symlinked file ranks below the real file
export function dedupeItems(items) {
  const key = it => it.k === 'kb' ? 'n:' + it.k + ':' + path.basename(it.p).toLowerCase() + ':' + it.s + ':' + it.m : 'n:' + it.k + ':' + path.basename(it.p).toLowerCase() + ':' + it.s
  // pass 1: same device+inode. pass 2: same name+size. Each pass keeps the best-ranked path.
  const pass = (list, keyFn) => {
    const m = new Map()
    for (const it of list) { const k = keyFn(it); if (k === null) { m.set(Symbol(), it); continue } const cur = m.get(k); if (!cur || rankItem(it) < rankItem(cur)) m.set(k, it) }
    return [...m.values()]
  }
  let out = pass(items, it => it.ino ? 'i:' + it.dev + ':' + it.ino + ':' + it.s : null)
  out = pass(out, key)
  return out
}

export function scanLibrary(roots, { maxFiles = MAX_FILES, resolve = resolveRoot } = {}) {
  const items = []; const seen = new Set(); let truncated = false
  const walk = (dir, depth) => {
    if (items.length >= maxFiles) { truncated = true; return }
    let real; try { real = fs.realpathSync(dir) } catch { return }
    if (seen.has(real) || depth > MAX_DEPTH) return
    seen.add(real)
    let ents; try { ents = fs.readdirSync(dir, { withFileTypes: true }) } catch { return }
    for (const e of ents) {
      if (e.name.startsWith('.')) continue
      const p = path.join(dir, e.name)
      let isDir = e.isDirectory(), isFile = e.isFile()
      if (e.isSymbolicLink()) { try { const s = fs.statSync(p); isDir = s.isDirectory(); isFile = s.isFile() } catch { continue } }
      if (isDir) { if (!SKIP_DIRS.has(e.name)) walk(p, depth + 1); continue }
      if (!isFile) continue
      const k = kindOf(e.name); if (!k) continue
      let st; try { st = fs.statSync(p) } catch { continue }
      if (k === 'kb' && st.size < 16) continue
      items.push({ p, k, t: titleOf(e.name), s: st.size, m: Math.round(st.mtimeMs), dev: st.dev, ino: st.ino, sym: e.isSymbolicLink() })
      if (items.length >= maxFiles) { truncated = true; return }
    }
  }
  const real = [...new Set((roots || []).map(r => { try { return resolve(r) } catch { return r } }))]
  for (const r of real) walk(r, 0)
  const merged = dedupeItems(items).map(({ dev, ino, sym, ...rest }) => rest)
  merged.sort((a, b) => a.p < b.p ? -1 : a.p > b.p ? 1 : 0)
  const counts = {}; for (const it of merged) counts[it.k] = (counts[it.k] || 0) + 1
  return { version: 2, scannedAt: Date.now(), roots: [...(roots || [])], items: merged, counts, truncated, removedDuplicates: items.length - merged.length }
}

export function tokens(q) { return String(q || '').toLowerCase().split(/[^\p{L}\p{N}]+/u).filter(t => t.length >= 2) }

export function searchLibrary(index, q, { kind = '', limit = 50 } = {}) {
  const toks = tokens(q); if (!index?.items) return []
  const out = []
  for (const it of index.items) {
    if (kind && it.k !== kind) continue
    const t = it.t.toLowerCase(), p = it.p.toLowerCase()
    let score = 0, all = true
    for (const tk of toks) {
      if (t.includes(tk)) score += t.split(/[^\p{L}\p{N}]+/u).includes(tk) ? 4 : 3
      else if (p.includes(tk)) score += 1
      else { all = false; break }
    }
    if (!toks.length) score = 1
    if (all && score > 0) out.push({ ...it, score })
  }
  out.sort((a, b) => b.score - a.score || a.t.localeCompare(b.t))
  return out.slice(0, limit)
}

// Short text from a notes/knowledge-base file around the first matching word (text formats only).
export function snippet(file, q, width = 320) {
  if (!/\.(md|txt|rst|html?)$/i.test(file)) return ''
  try {
    const st = fs.statSync(file); if (st.size > 2_000_000) return ''
    let text = fs.readFileSync(file, 'utf8'); if (/\.html?$/i.test(file)) text = text.replace(/<script[\s\S]*?<\/script>|<style[\s\S]*?<\/style>/gi, ' ').replace(/<[^>]+>/g, ' ')
    text = text.replace(/\s+/g, ' ')
    const low = text.toLowerCase(); let at = -1
    for (const t of tokens(q)) { at = low.indexOf(t); if (at >= 0) break }
    if (at < 0) at = 0
    const s = Math.max(0, at - Math.floor(width / 3))
    return text.slice(s, s + width).trim()
  } catch { return '' }
}

// Kiwix (Nomad's ZIM reader) full-text search. kiwix-serve answers OpenSearch XML at /search.
export function parseKiwixXml(xml) {
  const out = []
  for (const m of String(xml || '').matchAll(/<item>([\s\S]*?)<\/item>/g)) {
    const g = tag => (m[1].match(new RegExp('<' + tag + '>([\\s\\S]*?)</' + tag + '>')) || [])[1] || ''
    const clean = s => s.replace(/<!\[CDATA\[|\]\]>/g, '').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/<[^>]+>/g, '').replace(/&amp;/g, '&').replace(/\s+/g, ' ').trim()
    out.push({ title: clean(g('title')), link: clean(g('link')), text: clean(g('description')).slice(0, 400), book: clean(g('book') ? g('book').replace(/<title>|<\/title>/g, '') : '') })
  }
  return out
}

export async function kiwixSearch(base, q, { limit = 5, timeout = 4000, fetchImpl = fetch } = {}) {
  if (!base || !tokens(q).length) return []
  const url = base.replace(/\/$/, '') + '/search?format=xml&pageLength=' + limit + '&pattern=' + encodeURIComponent(q)
  try {
    const r = await fetchImpl(url, { signal: AbortSignal.timeout(timeout) })
    if (!r.ok) return []
    return parseKiwixXml(await r.text()).slice(0, limit).map(h => ({ ...h, link: h.link.startsWith('http') ? h.link : base.replace(/\/$/, '') + h.link }))
  } catch { return [] }
}

export function wantsLibrary(text) {
  return /^\s*\/lib(rary)?\b|\b(my|offline|the) (library|ebooks?|books|music|songs|videos|movies|zims?|wiki(pedia)?|knowledge base|notes)\b|\b(kiwix|zim file|in my library|offline (docs|manuals?|references?))\b/i.test(String(text || ''))
}

export function stripLibraryCommand(text) { return String(text || '').replace(/^\s*\/lib(rary)?\b:?\s*/i, '') }

// System-prompt block with real matches, so the model answers from the user's own offline library.
export function libraryBlock(q, hits, zimHits = []) {
  if (!hits.length && !zimHits.length) return 'Offline library: no matching items were found for "' + q + '". Say so plainly; do not invent titles.'
  const lines = ['Offline library matches for "' + q + '" (real files on this computer; mention only these, with their paths):']
  for (const h of hits.slice(0, 10)) {
    lines.push('- [' + h.k + '] ' + h.t + ' - ' + h.p)
    const sn = h.k === 'kb' ? snippet(h.p, q) : ''
    if (sn) lines.push('  excerpt: ' + sn)
  }
  for (const z of zimHits.slice(0, 5)) lines.push('- [zim article] ' + z.title + (z.book ? ' (' + z.book + ')' : '') + ' - ' + z.link + (z.text ? '\n  excerpt: ' + z.text : ''))
  return lines.join('\n')
}

export function loadIndex(file) { try { return JSON.parse(fs.readFileSync(file, 'utf8')) } catch { return null } }
export function saveIndex(file, index) { fs.mkdirSync(path.dirname(file), { recursive: true }); const tmp = file + '.tmp'; fs.writeFileSync(tmp, JSON.stringify(index)); fs.renameSync(tmp, file) }
export function staleIndex(index, maxAgeH = 24) { return !index || !index.scannedAt || index.version !== 2 || Date.now() - index.scannedAt > maxAgeH * 3600e3 }   // 2.9.6: version 2 = one entry per real file; older indexes rescan once
