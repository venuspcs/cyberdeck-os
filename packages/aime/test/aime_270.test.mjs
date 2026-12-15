// AIME 2.7.0: role dispatch, engine pick + GPU status + API key, HF download, web research, xz ZIM, EPUB text,
// Nomad downloads, Optane folder, security fixes.
import assert from 'node:assert/strict'
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import zlib from 'node:zlib'; import { spawnSync } from 'node:child_process'
import * as R from '../src/roles.mjs'
import { parseDevices, gpuStatus, pickEngine, hfUrl, hfDownload, Engine } from '../src/llamacpp.mjs'
import * as RS from '../src/research.mjs'
import * as N from '../src/nomaddl.mjs'
import { epubText, zipEntries } from '../src/ziplite.mjs'
import { Zim } from '../src/zim.mjs'
import * as F from '../src/faststore.mjs'
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'aime270-'))

// role dispatch
const peers = [{ name: 'Mini', roles: ['tester', 'library'], remoteJobs: true, load: 0.2 }, { name: 'Rig', roles: ['coder'], remoteJobs: false }]
assert.deepEqual(R.resolveRoleTarget('role', 'run the unit tests', peers), { runOn: 'Mini', role: 'tester', peer: 'Mini' })
assert.equal(R.resolveRoleTarget('role:coder', 'x', peers).runOn, 'local', 'peer with remote jobs off is skipped')
assert.equal(R.resolveRoleTarget('auto', 'x', peers).runOn, 'auto')

// engine: devices, GPU status, pick, HF url
const devs = parseDevices('Available devices:\n  Vulkan0: NVIDIA GeForce RTX 3060 Ti (8192 MiB, 3692 MiB free)\n')
assert.deepEqual(devs[0], { id: 'Vulkan0', name: 'NVIDIA GeForce RTX 3060 Ti', totalMiB: 8192, freeMiB: 3692 })
assert.deepEqual(gpuStatus(devs, ['-ngl', '999']), { device: 'NVIDIA GeForce RTX 3060 Ti', layers: 'all', usesGpu: true })
assert.equal(gpuStatus(devs, ['-ngl', '999', '-ot', 'x']).layers, 'all (experts on CPU)'); assert.equal(gpuStatus([], ['-ngl', '999']).usesGpu, false)
assert.equal(pickEngine({ runs: true, mode: 'gpu' }).engine, 'ollama'); assert.equal(pickEngine({ runs: true, mode: 'moe-stream' }).engine, 'llamacpp'); assert.equal(pickEngine({ runs: false, notes: ['too big'] }).engine, 'none'); assert.equal(pickEngine({ runs: true, mode: 'mmap-stream' }, { engineAvailable: false }).engine, 'ollama')
assert.equal(hfUrl('unsloth/Qwen4-35B-A3B-GGUF', 'Qwen4-35B-A3B-Q4_K_M.gguf'), 'https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/resolve/main/Qwen4-35B-A3B-Q4_K_M.gguf')
assert.throws(() => hfUrl('../etc', 'x.gguf')); assert.throws(() => hfUrl('a/b', '../../x.gguf')); assert.throws(() => hfUrl('a/b', 'x.bin'))
const body = (b) => ({ ok: true, headers: new Map([['content-length', String(b.length)]]), body: (async function* () { yield b })() })
const st = await hfDownload('a/b', 'm.gguf', dir, { fetchImpl: async () => body(Buffer.from('GGUFxxxx')) }); assert.ok(st.done && fs.existsSync(st.dest))
const bad = await hfDownload('a/b', 'n.gguf', dir, { fetchImpl: async () => body(Buffer.from('<html>')) }); assert.match(bad.error, /not a GGUF/); assert.ok(!fs.existsSync(bad.dest))
assert.equal(new Engine({ bin: '' }).status().gpu.usesGpu, false)

// web research without SearXNG
const ddg = '<div class="result"><a rel="nofollow" class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fwww.cdc.gov%2Fwater&amp;rut=x">Make <b>Water</b> Safe</a><a class="result__snippet" href="x">Boil water for <b>1 minute</b>.</a></div>'
const w = RS.parseDdg(ddg); assert.deepEqual(w[0], { kind: 'web', title: 'Make Water Safe', where: 'https://www.cdc.gov/water', text: 'Boil water for 1 minute.' })
const wr = await RS.webResearch('water', { searxURL: 'http://s', fetchImpl: async u => String(u).startsWith('http://s') ? { ok: false } : { ok: true, text: async () => ddg } }); assert.equal(wr[0].where, 'https://www.cdc.gov/water')

// Nomad downloads
const opds = '<feed><entry><title>Medicine</title><name>wikipedia_en_medicine</name><language>eng</language><articleCount>70000</articleCount><link rel="http://opds-spec.org/acquisition/open-access" type="application/x-zim" href="https://download.kiwix.org/zim/wikipedia/wikipedia_en_medicine_maxi_2026-01.zim.meta4" length="2000000000" /></entry></feed>'
const cat = N.parseOpds(opds); assert.equal(cat[0].url, 'https://download.kiwix.org/zim/wikipedia/wikipedia_en_medicine_maxi_2026-01.zim'); assert.equal(cat[0].sizeBytes, 2e9)
assert.ok(N.allowedUrl(cat[0].url)); assert.ok(N.allowedUrl('https://lb.download.kiwix.org/zim/wikipedia/wikipedia_en_ray-charles_maxi_2026-10.zim'), 'real catalog host (found on the Mini)'); assert.ok(!N.allowedUrl('http://download.kiwix.org/a.zim')); assert.ok(!N.allowedUrl('https://evil.example/a.zim')); await assert.rejects(N.download('https://evil.example/a.zim', dir), /only https ZIM/)
const zd = await N.download('https://download.kiwix.org/zim/t.zim', path.join(dir, 'lib'), { fetchImpl: async () => body(Buffer.from('ZIMDATA')) }); await new Promise(r => setTimeout(r, 50)); assert.ok(zd.done && fs.existsSync(path.join(dir, 'lib', 't.zim')))

// EPUB text for meaning search (real zip made with python's zipfile)
const ep = path.join(dir, 'b.epub')
spawnSync('python3', ['-c', 'import zipfile,sys; z=zipfile.ZipFile(sys.argv[1],"w",zipfile.ZIP_DEFLATED); z.writestr("mimetype","application/epub+zip"); z.writestr("OEBPS/ch1.xhtml","<html><body><p>Boil water for one minute to kill germs.</p></body></html>"); z.close()', ep])
assert.ok(zipEntries(ep).has('OEBPS/ch1.xhtml')); assert.match(epubText(ep), /Boil water for one minute/); assert.equal(epubText(path.join(dir, 'missing.epub')), '')

// xz ZIM cluster (old ZIMs)
if (spawnSync('xz', ['--version']).status === 0) {
  const blobs = [Buffer.from('<p>old xz article</p>')]; const offs = Buffer.alloc(8); offs.writeUInt32LE(8, 0); offs.writeUInt32LE(8 + blobs[0].length, 4)
  const xzd = spawnSync('xz', ['-c', '--format=xz'], { input: Buffer.concat([offs, ...blobs]) }).stdout
  const cluster = Buffer.concat([Buffer.from([4]), xzd])
  const h = Buffer.alloc(80), mime = Buffer.from('text/html\0\0'), d = Buffer.concat([Buffer.from([0, 0, 0, 65, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]), Buffer.from('Old\0Old\0')])
  const urlPos = 80 + mime.length, titlePos = urlPos + 8, dPos = titlePos + 4, cpPos = dPos + d.length, cPos = cpPos + 8, ck = cPos + cluster.length
  h.writeUInt32LE(72173914, 0); h.writeUInt16LE(5, 4); h.writeUInt32LE(1, 24); h.writeUInt32LE(1, 28); h.writeBigUInt64LE(BigInt(urlPos), 32); h.writeBigUInt64LE(BigInt(titlePos), 40); h.writeBigUInt64LE(BigInt(cpPos), 48); h.writeBigUInt64LE(80n, 56); h.writeBigUInt64LE(BigInt(ck), 72)
  const up = Buffer.alloc(8); up.writeBigUInt64LE(BigInt(dPos)); const tp = Buffer.alloc(4); const cp = Buffer.alloc(8); cp.writeBigUInt64LE(BigInt(cPos))
  const zf = path.join(dir, 'old.zim'); fs.writeFileSync(zf, Buffer.concat([h, mime, up, tp, d, cp, cluster, Buffer.alloc(16)]))
  const z = new Zim(zf); assert.equal(z.contentNs, 'A'); assert.match(z.article('Old').html, /old xz article/); z.close()
} else console.log('xz not on this box: xz ZIM test skipped')

// Optane folder
assert.equal(F.cacheTier({ storage: { optaneDir: path.join(dir, 'opt') } }, [], dir).tier, 'optane')

// wiring + security
const srv = fs.readFileSync(new URL('../src/server.mjs', import.meta.url), 'utf8'); const lc = fs.readFileSync(new URL('../src/llamacpp.mjs', import.meta.url), 'utf8')
for (const ep2 of ['/api/engine/pick', '/api/engine/hf', '/api/storage/optane', '/api/nomad/catalog', '/api/nomad/download']) assert.ok(srv.includes("'" + ep2 + "'"), ep2)
assert.match(lc, /args\.push\('--api-key', this\.apiKey\)/, 'llama-server needs a key'); assert.match(srv, /apiKey: engine\.apiKey/)
assert.match(srv, /system folders are not allowed/); assert.match(srv, /only GGUFs AIME downloaded/); assert.match(srv, /consent !== true/)
assert.match(srv, /version: '2\.(7\.[01]|8\.[01234567])'/); assert.match(srv, /ROLES\.resolveRoleTarget\(runOn, task, peers\.list\(\)\)/)
fs.rmSync(dir, { recursive: true, force: true })
console.log('aime_270 ok')
