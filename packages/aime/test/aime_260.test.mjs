// AIME 2.6.0: ZIM reader, llama.cpp engine helpers, Optane cache tier, meaning search, research.
import assert from 'node:assert/strict'
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import zlib from 'node:zlib'
import { Zim, searchZims, readArticle, htmlToText } from '../src/zim.mjs'
import { ollamaGguf, engineArgs, gpuFromLog, findBinary, Engine } from '../src/llamacpp.mjs'
import * as F from '../src/faststore.mjs'
import * as E from '../src/embed.mjs'
import * as RS from '../src/research.mjs'

const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'aime260-'))
// ---- build a tiny ZIM (major 6, minor 1, namespace C, zstd cluster)
function makeZim(file, listing = false) {
  const blobs = [Buffer.from('<html><body><h1>First aid</h1><p>Stop the bleeding first.</p></body></html>'), Buffer.from('<html><body><h1>Tourniquet</h1><p>Place it 2-3 inches above the wound.</p></body></html>')]
  const lst = Buffer.alloc(8); lst.writeUInt32LE(0, 0); lst.writeUInt32LE(2, 4); blobs.push(lst)
  const offs = Buffer.alloc(16); let o = 16; offs.writeUInt32LE(o, 0); blobs.forEach((b, i) => { o += b.length; offs.writeUInt32LE(o, 4 * (i + 1)) })
  const cluster = Buffer.concat([Buffer.from([5]), zlib.zstdCompressSync(Buffer.concat([offs, ...blobs]))])
  const art = (url, title, blob) => { const h = Buffer.alloc(16); h.writeUInt16LE(0, 0); h[3] = 67; h.writeUInt32LE(0, 8); h.writeUInt32LE(blob, 12); return Buffer.concat([h, Buffer.from(url + '\0' + title + '\0')]) }
  const red = (url, title, to) => { const h = Buffer.alloc(12); h.writeUInt16LE(0xffff, 0); h[3] = 67; h.writeUInt32LE(to, 8); return Buffer.concat([h, Buffer.from(url + '\0' + title + '\0')]) }
  const dirents = [art('First_aid', 'First aid', 0), red('TQ', 'TQ', 2), art('Tourniquet', 'Tourniquet', 1)]
  if (listing) { const x = art('listing/titleOrdered/v1', 'listing/titleOrdered/v1', 2); x[3] = 88; dirents.push(x) }
  const mime = Buffer.from('text/html\0\0'); const n = dirents.length
  const mimePos = 80, urlPos = mimePos + mime.length, titlePos = urlPos + n * 8, direntPos = titlePos + n * 4
  let p = direntPos; const dpos = dirents.map(d => { const x = p; p += d.length; return x })
  const clPtrPos = p, clPos = clPtrPos + 8, checksumPos = clPos + cluster.length
  const h = Buffer.alloc(80); h.writeUInt32LE(72173914, 0); h.writeUInt16LE(6, 4); h.writeUInt16LE(1, 6); h.writeUInt32LE(n, 24); h.writeUInt32LE(1, 28)
  h.writeBigUInt64LE(BigInt(urlPos), 32); h.writeBigUInt64LE(listing ? 0xffffffffffffffffn : BigInt(titlePos), 40); h.writeBigUInt64LE(BigInt(clPtrPos), 48); h.writeBigUInt64LE(BigInt(mimePos), 56); h.writeUInt32LE(0, 64); h.writeUInt32LE(0xffffffff, 68); h.writeBigUInt64LE(BigInt(checksumPos), 72)
  const up = Buffer.alloc(n * 8); dpos.forEach((x, i) => up.writeBigUInt64LE(BigInt(x), i * 8))
  const tp = Buffer.alloc(n * 4); dirents.forEach((x, i) => tp.writeUInt32LE(i, i * 4))
  const cp = Buffer.alloc(8); cp.writeBigUInt64LE(BigInt(clPos), 0)
  fs.writeFileSync(file, Buffer.concat([h, mime, up, tp, ...dirents, cp, cluster, Buffer.alloc(16)]))
}
const zf = path.join(dir, 'medicine.zim'); makeZim(zf)
const z = new Zim(zf); assert.equal(z.count, 3); assert.deepEqual(z.mimes, ['text/html']); assert.equal(z.contentNs, 'C')
assert.deepEqual(z.searchTitles('tour').map(x => x.title), ['Tourniquet'])
assert.deepEqual(z.searchTitles('first').map(x => x.path), ['First_aid'])
assert.equal(z.article('TQ').title, 'Tourniquet', 'redirect followed'); z.close()
// 2.6.1: libzim 7+ ZIMs: no title pointer list in the header, titles come from X/listing/titleOrdered/v1
const zf2 = path.join(dir, 'new.zim'); makeZim(zf2, true); const z2 = new Zim(zf2)
assert.equal(z2.titlePtrPos, 0); assert.equal(z2.titleCount, 2); assert.deepEqual(z2.searchTitles('tour').map(x => x.title), ['Tourniquet']); assert.deepEqual(z2.searchTitles('f').map(x => x.title), ['First aid']); z2.close()
const a = readArticle(zf, 'Tourniquet'); assert.match(a.text, /2-3 inches above the wound/); assert.equal(readArticle(zf, 'Nope'), null)
assert.equal(searchZims([zf, path.join(dir, 'missing.zim')], 'first aid')[0].file, zf)
assert.throws(() => new Zim(path.join(dir, '..', path.basename(dir), 'medicine.zim') + '.x'))
assert.equal(htmlToText('<p>a&amp;b</p><script>x<\/script>'), 'a&b')

// ---- llama.cpp engine helpers
const root = path.join(dir, 'ollama'); const blob = 'sha256-' + 'a'.repeat(64)
fs.mkdirSync(path.join(root, 'manifests/registry.ollama.ai/library/qwen3'), { recursive: true }); fs.mkdirSync(path.join(root, 'blobs'), { recursive: true })
fs.writeFileSync(path.join(root, 'manifests/registry.ollama.ai/library/qwen3/30b-a3b'), JSON.stringify({ layers: [{ mediaType: 'application/vnd.ollama.image.model', digest: 'sha256:' + 'a'.repeat(64), size: 18e9 }] }))
fs.writeFileSync(path.join(root, 'blobs', blob), 'GGUF')
assert.equal(ollamaGguf('qwen3:30b-a3b', [root]).file, path.join(root, 'blobs', blob)); assert.equal(ollamaGguf('ollama/qwen3:30b-a3b', [root]).sizeGB, 18); assert.equal(ollamaGguf('nope:1b', [root]), null)
const plan = F.planModel({ sizeGB: 18, moe: true, activeGB: 1.8, vramGB: 8, ramGB: 12, drive: 'nvme' })
const args = engineArgs({ gguf: '/m.gguf', plan }); assert.ok(args.includes('--host') && args[args.indexOf('--host') + 1] === '127.0.0.1', 'loopback only'); assert.ok(args.includes('-ot'))
const g = gpuFromLog('ggml_vulkan: 0 = NVIDIA GeForce RTX 3060 Ti (NVIDIA) | uma: 0\nload_tensors: offloaded 29/29 layers to GPU\n'); assert.equal(g.device, 'NVIDIA GeForce RTX 3060 Ti (NVIDIA)'); assert.equal(g.layers, 29); assert.ok(g.usesGpu)
assert.equal(gpuFromLog('').usesGpu, false)
assert.equal(typeof findBinary({}), 'string')
const eng = new Engine({ bin: '' }); assert.equal(eng.status().available, false); await assert.rejects(eng.start({ gguf: '/x' }), /not in this build/); await assert.rejects(eng.slot('save', 'x'), /not running/)

// ---- Optane cache tier
const drives = [{ name: 'nvme1n1', kind: 'optane', speed: 4, mounts: [{ mount: path.join(dir, 'optane') }] }, { name: 'nvme0n1', kind: 'nvme', speed: 3, mounts: [{ mount: dir }] }]
assert.equal(F.cacheTier({}, drives, path.join(dir, 'data')).tier, 'optane')
assert.equal(F.cacheTier({}, drives, path.join(dir, 'data'), () => false).tier, 'nvme')
assert.equal(F.cacheTier({ storage: { cacheDir: '/c' } }, [], '/d', () => false).tier, 'custom')

// ---- meaning search with a fake embedder (bag of words)
const vocab = ['water', 'purify', 'bleach', 'bleeding', 'tourniquet', 'radio', 'antenna', 'clean', 'drink', 'wound']
const fakeEmbed = async (url, opt) => { const inp = JSON.parse(opt.body).input; return { ok: true, json: async () => ({ embeddings: inp.map(t => vocab.map(w => (String(t).toLowerCase().match(new RegExp(w, 'g')) || []).length + (w === 'water' && /drink|clean/i.test(t) ? 1 : 0))) }) } }
const index = { items: [{ p: '/l/Water Purification Guide.epub', k: 'ebook', t: 'Water Purification Guide', m: 1 }, { p: '/l/Ham Antenna Builds.pdf', k: 'kb', t: 'Ham Antenna Builds radio', m: 1 }, { p: '/l/Tourniquet Use.mp4', k: 'video', t: 'Tourniquet Use wound bleeding', m: 1 }] }
const vec = await E.buildVectors(index, { base: 'http://o', fetchImpl: fakeEmbed }); assert.equal(vec.rows.length, 3); assert.equal(vec.added, 3)
const again = await E.buildVectors(index, { base: 'http://o', fetchImpl: fakeEmbed, prev: vec }); assert.equal(again.added, 0, 'unchanged files are not re-embedded')
const s = await E.semanticSearch(index, vec, 'how do I make clean drinking water', { base: 'http://o', fetchImpl: fakeEmbed }); assert.equal(s.mode, 'meaning'); assert.equal(s.results[0].t, 'Water Purification Guide')
assert.equal((await E.semanticSearch(index, null, 'x', { keyword: [index.items[1]] })).mode, 'keyword')
await assert.rejects(E.embedTexts('http://o', 'm', ['x'], { fetchImpl: async () => ({ ok: false, status: 404 }) }), /Pull it in Local AI/)

// ---- research
assert.ok(RS.wantsResearch('/research how to purify water')); assert.equal(RS.researchQuestion('/research: water'), 'water')
const src = [{ kind: 'ebook', title: 'Water Guide', where: '/l/w.epub', text: 'boil 1 minute' }, { kind: 'web', title: 'CDC', where: 'https://cdc.gov', text: '' }]
const pr = RS.buildPrompt('how long to boil water', src); assert.match(pr.system, /\[1\] \(ebook\) Water Guide/); assert.match(pr.system, /Cite them/)
assert.deepEqual(RS.usedSources('Boil it 1 minute [1].', src).map(x => x.cited), [true, false])
assert.deepEqual(await RS.webSearch('', 'x'), []); assert.deepEqual(await RS.webSearch('http://s', 'x', { fetchImpl: async () => { throw new Error('offline') } }), [])
const ws = await RS.webSearch('http://s', 'x', { fetchImpl: async () => ({ ok: true, json: async () => ({ results: [{ title: 'T', url: 'https://t', content: 'c' }] }) }) }); assert.equal(ws[0].kind, 'web')

// ---- wiring
const here = p => fs.readFileSync(new URL(p, import.meta.url), 'utf8')
const srv = here('../src/server.mjs')
for (const ep of ['/api/engine', '/api/engine/start', '/api/engine/stop', '/api/engine/cache', '/api/library/meaning', '/api/library/embed', '/api/zim/search', '/api/zim/article', '/api/research']) assert.ok(srv.includes("'" + ep + "'"), ep)
assert.match(srv, /version: '2\.[678]\.[01234567]'/); assert.match(srv, /the llama.cpp engine is not running/); assert.match(srv, /if \(!zimFiles\(\)\.includes\(f\)\)/, 'ZIM reader only opens library ZIMs')
const man = here('../flatpak/io.github.venuspcs.AIME.yml'); assert.match(man, /name: llama-cpp/); assert.match(man, /-DGGML_VULKAN=ON/); assert.match(man, /--filesystem=~\/\.ollama\/models:ro/)
assert.ok(!man.split('\n').filter(l => /^\s*url:/.test(l)).some(l => /x86_64|amd64/.test(l)), 'no x86-only source URLs (ARM64 builds possible)')
fs.rmSync(dir, { recursive: true, force: true })
console.log('aime_260 ok')
