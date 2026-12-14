// 2.7.0: tiny read-only ZIP reader (EPUB text for meaning search). Stored and deflate entries only.
import fs from 'node:fs'; import zlib from 'node:zlib'
export function zipEntries(file) {
  const b = fs.readFileSync(file); let e = b.length - 22
  while (e >= 0 && b.readUInt32LE(e) !== 0x06054b50) e--
  if (e < 0) throw new Error('not a zip')
  const n = b.readUInt16LE(e + 10); let p = b.readUInt32LE(e + 16); const out = new Map()
  for (let i = 0; i < n && b.readUInt32LE(p) === 0x02014b50; i++) {
    const method = b.readUInt16LE(p + 10), csize = b.readUInt32LE(p + 20), nlen = b.readUInt16LE(p + 28), xlen = b.readUInt16LE(p + 30), clen = b.readUInt16LE(p + 32), loc = b.readUInt32LE(p + 42)
    const name = b.toString('utf8', p + 46, p + 46 + nlen)
    out.set(name, () => { const ln = b.readUInt16LE(loc + 26), lx = b.readUInt16LE(loc + 28); const d = b.subarray(loc + 30 + ln + lx, loc + 30 + ln + lx + csize); return method === 0 ? d : zlib.inflateRawSync(d) })
    p += 46 + nlen + xlen + clen
  }
  return out
}
export function epubText(file, max = 1500) {
  try {
    const z = zipEntries(file); let txt = ''
    for (const [name, get] of [...z.entries()].filter(([n]) => /\.x?html?$/i.test(n)).sort(([a], [b]) => a.localeCompare(b, undefined, { numeric: true }))) {
      txt += ' ' + get().toString('utf8').replace(/<(script|style)[\s\S]*?<\/\1>/gi, ' ').replace(/<[^>]+>/g, ' ').replace(/&[a-z#0-9]+;/gi, ' ').replace(/\s+/g, ' ')
      if (txt.length > max * 2) break
    }
    return txt.trim().slice(0, max)
  } catch { return '' }
}
