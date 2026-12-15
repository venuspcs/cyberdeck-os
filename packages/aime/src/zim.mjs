// 2.6.0: read ZIM files directly (no Kiwix needed). Title search and article text, zstd or uncompressed
// clusters (xz/LZMA clusters from old ZIMs are reported as unsupported). Read-only.
import fs from 'node:fs'; import zlib from 'node:zlib'; import { spawnSync } from 'node:child_process'

const MAGIC = 72173914
export class Zim {
  constructor(file) {
    this.file = file; this.fd = fs.openSync(file, 'r')
    const h = this.read(0, 80)
    if (h.readUInt32LE(0) !== MAGIC) { this.close(); throw new Error('not a ZIM file') }
    this.major = h.readUInt16LE(4); this.minor = h.readUInt16LE(6)
    this.count = h.readUInt32LE(24); this.clusterCount = h.readUInt32LE(28)
    this.urlPtrPos = Number(h.readBigUInt64LE(32)); this.titlePtrPos = Number(h.readBigUInt64LE(40))
    this.clusterPtrPos = Number(h.readBigUInt64LE(48)); this.mimeListPos = Number(h.readBigUInt64LE(56))
    this.mainPage = h.readUInt32LE(64); this.checksumPos = Number(h.readBigUInt64LE(72))
    this.mimes = []; const ml = this.read(this.mimeListPos, 4096); let s = 0
    for (let i = 0; i < ml.length; i++) if (ml[i] === 0) { if (i === s) break; this.mimes.push(ml.toString('utf8', s, i)); s = i + 1 }
    this.size = fs.fstatSync(this.fd).size
    // 2.6.1: ZIMs made by libzim 7+ have no title pointer list in the header (0xffff...); their title order is in
    // the X/listing/titleOrdered/v1 (front articles) or v0 (all entries) blob instead.
    this.titleList = null; this.titleCount = this.count
    if (!(this.titlePtrPos > 0 && this.titlePtrPos < this.size)) {
      this.titlePtrPos = 0
      for (const v of ['listing/titleOrdered/v1', 'listing/titleOrdered/v0']) {
        const d = this.findUrl('X', v)
        if (d && d.redirect === undefined) { this.titleList = this.blob(d.cluster, d.blob); this.titleCount = this.titleList.length >> 2; break }
      }
    }
  }
  close() { try { fs.closeSync(this.fd) } catch {} }
  read(pos, len) { const b = Buffer.alloc(len); const n = fs.readSync(this.fd, b, 0, len, pos); return b.subarray(0, n) }
  direntAt(idx) {
    const off = Number(this.read(this.urlPtrPos + idx * 8, 8).readBigUInt64LE(0))
    const b = this.read(off, 2048)
    const mime = b.readUInt16LE(0), ns = String.fromCharCode(b[3]), redirect = mime === 0xffff
    let p = redirect ? 12 : 16
    const z1 = b.indexOf(0, p); const url = b.toString('utf8', p, z1); const z2 = b.indexOf(0, z1 + 1)
    const title = b.toString('utf8', z1 + 1, z2) || url
    return redirect ? { idx, ns, url, title, redirect: b.readUInt32LE(8) } : { idx, ns, url, title, mime: this.mimes[mime] || '', cluster: b.readUInt32LE(8), blob: b.readUInt32LE(12) }
  }
  titleIdx(i) { return this.titleList ? this.titleList.readUInt32LE(i * 4) : this.read(this.titlePtrPos + i * 4, 4).readUInt32LE(0) }
  get hasTitles() { return !!this.titleList || this.titlePtrPos > 0 }
  get contentNs() { return this.major >= 6 && this.minor >= 1 ? 'C' : 'A' }
  // first title-ordered position whose (ns,title) >= (ns,prefix)
  lowerBound(ns, prefix) {
    let lo = 0, hi = this.titleCount
    while (lo < hi) { const mid = (lo + hi) >> 1; const d = this.direntAt(this.titleIdx(mid)); const k = d.ns + d.title
      if (k < ns + prefix) lo = mid + 1; else hi = mid }
    return lo
  }
  searchTitles(q, limit = 10) {
    const ns = this.contentNs, out = [], seen = new Set(), query = String(q || '').trim(); if (!query || !this.hasTitles) return out
    const variants = [...new Set([query, query[0].toUpperCase() + query.slice(1), query.toLowerCase(), query.replace(/\b\w/g, c => c.toUpperCase())])]
    for (const v of variants) {
      for (let i = this.lowerBound(ns, v); i < this.titleCount && out.length < limit; i++) {
        const d = this.direntAt(this.titleIdx(i)); if (d.ns !== ns || !d.title.startsWith(v)) break
        if (seen.has(d.url)) continue; seen.add(d.url)
        if (d.redirect !== undefined || /html/.test(d.mime)) out.push({ title: d.title, path: d.url })
      }
    }
    return out
  }
  resolve(d, depth = 0) { while (d.redirect !== undefined && depth++ < 5) d = this.direntAt(d.redirect); return d }
  findUrl(ns, url) {
    let lo = 0, hi = this.count
    while (lo < hi) { const mid = (lo + hi) >> 1; const d = this.direntAt(mid); const k = d.ns + d.url; if (k < ns + url) lo = mid + 1; else hi = mid }
    if (lo < this.count) { const d = this.direntAt(lo); if (d.ns === ns && d.url === url) return d }
    return null
  }
  blob(cluster, blob) {
    const ptr = i => Number(this.read(this.clusterPtrPos + i * 8, 8).readBigUInt64LE(0))
    const start = ptr(cluster), end = cluster + 1 < this.clusterCount ? ptr(cluster + 1) : this.checksumPos
    const raw = this.read(start, end - start); const info = raw[0], comp = info & 0x0f, ext = (info & 0x10) !== 0
    let data
    if (comp === 0 || comp === 1) data = raw.subarray(1)
    else if (comp === 5) data = zlib.zstdDecompressSync(raw.subarray(1))
    else if (comp === 4) {   // 2.7.0: old xz/LZMA ZIMs, decoded with the runtime's xz tool
      const r = spawnSync('xz', ['-dc', '--single-stream'], { input: raw.subarray(1), maxBuffer: 1 << 30 })
      if (r.status !== 0 && !(r.stdout?.length)) throw new Error('could not decode an xz cluster: ' + String(r.stderr || r.error || '').slice(0, 120))
      data = r.stdout
    }
    else throw new Error('unknown ZIM compression ' + comp)
    const os_ = ext ? 8 : 4, rd = i => ext ? Number(data.readBigUInt64LE(i * 8)) : data.readUInt32LE(i * 4)
    const n = rd(0) / os_
    if (blob >= n - 1) throw new Error('blob out of range')
    return data.subarray(rd(blob), rd(blob + 1))
  }
  article(path) {
    const d0 = this.findUrl(this.contentNs, path) || this.findUrl('A', path); if (!d0) return null
    const d = this.resolve(d0); if (d.redirect !== undefined) return null
    return { title: d.title, path: d.url, mime: d.mime, html: this.blob(d.cluster, d.blob).toString('utf8') }
  }
}

export function htmlToText(html) {
  return String(html || '').replace(/<(script|style)[\s\S]*?<\/\1>/gi, ' ').replace(/<br\s*\/?>|<\/(p|div|h\d|li|tr)>/gi, '\n').replace(/<[^>]+>/g, ' ')
    .replace(/&nbsp;/g, ' ').replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/[ \t]+/g, ' ').replace(/\n\s*\n+/g, '\n\n').trim()
}

export function searchZims(files, q, limit = 10) {
  const out = []
  for (const f of files || []) {
    let z; try { z = new Zim(f) } catch { continue }
    try { for (const h of z.searchTitles(q, limit)) out.push({ ...h, file: f }) } catch {} finally { z.close() }
    if (out.length >= limit) break
  }
  return out.slice(0, limit)
}

export function readArticle(file, path, maxChars = 20000) {
  const z = new Zim(file)
  try { const a = z.article(path); if (!a) return null; return { ...a, text: htmlToText(a.html).slice(0, maxChars) } } finally { z.close() }
}

// 2.9.6: open a whole ZIM in place (reads only the header, a few directory entries and one cluster; never the whole file).
export function zimInfo(file) {
  const z = new Zim(file)
  try {
    let main = null
    try {
      let d = z.mainPage !== 0xffffffff && z.mainPage < z.count ? z.direntAt(z.mainPage) : null
      if (d) { d = z.resolve(d); if (d.redirect === undefined) main = d }
      if (!main && z.hasTitles) {   // no main page entry: first HTML article in title order
        for (let i = z.lowerBound(z.contentNs, ''); i < z.titleCount && i < 400; i++) { const e = z.resolve(z.direntAt(z.titleIdx(i))); if (e.ns !== z.contentNs) break; if (e.redirect === undefined && /html/.test(e.mime)) { main = e; break } }
      }
    } catch { main = null }
    const out = { file, name: String(file).split('/').pop(), size: z.size, articles: z.count, version: z.major + '.' + z.minor, hasTitles: z.hasTitles, mainPath: main ? main.url : '', mainTitle: main ? main.title : '' }
    if (main) { try { const a = z.blob(main.cluster, main.blob).toString('utf8'); out.mainHtml = a.slice(0, 400000) } catch { out.mainHtml = '' } }
    return out
  } finally { z.close() }
}
