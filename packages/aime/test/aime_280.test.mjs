// AIME 2.8.0 tests
import assert from 'node:assert/strict'
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'
import * as A from '../src/aime28.mjs'
import { gpuStatus } from '../src/llamacpp.mjs'
import { libraryDir } from '../src/nomaddl.mjs'
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'aime280-'))
// A1 paths
assert.equal(A.validBase('/etc/x'), ''); assert.equal(A.validBase('/run/host/usr'), ''); assert.equal(A.validBase('/'), '')
const p = A.savePaths(dir, path.join(dir, 'drive', 'AIME')); assert.ok(fs.existsSync(p.projects) && fs.existsSync(p.library) && fs.existsSync(p.downloads)); assert.equal(A.loadPaths(dir).base, path.join(dir, 'drive', 'AIME'))
assert.throws(() => A.savePaths(dir, '/etc/aime'))
const legacy = path.join(dir, 'home', 'AIME-Projects'); fs.mkdirSync(path.join(legacy, 'scratch'), { recursive: true }); fs.writeFileSync(path.join(legacy, 'scratch', 'a.txt'), 'x')
assert.equal(A.defaultProjects(dir, path.join(dir, 'home')), legacy); assert.equal(A.defaultProjects(dir, path.join(dir, 'nohome')), path.join(dir, 'projects'))
assert.deepEqual(A.moveContents(legacy, p.projects), ['scratch']); assert.ok(fs.existsSync(path.join(p.projects, 'scratch', 'a.txt'))); assert.ok(!fs.existsSync(legacy))
assert.ok(!libraryDir({}).endsWith('AIME-Library'), 'no ~/AIME-Library default')
// A6
const dd = A.dedupeSkipped([{ c: { model: 'qwen3:32b', sizeGB: 20 }, fit: { why: 'needs 23.5 GB, 6.1 GB free' } }, { c: { model: 'qwen3:32b', sizeGB: 20 }, fit: { why: 'needs 23.5 GB, 7.4 GB free' } }, { c: { model: 'gemma3:27b' }, fit: { why: 'x' } }])
assert.equal(dd.list.length, 2); assert.equal(dd.freeGB, 7.4)
// A7
assert.equal(gpuStatus([{ name: 'Intel UHD 620' }], ['-ngl', '0%']).layers, 'none (CPU)'); assert.equal(gpuStatus([{ name: 'X' }], ['-ngl', '50%']).layers, '50% of layers')
// A2
assert.equal(A.xHandle('https://x.com/angelastarstars'), 'angelastarstars'); assert.equal(A.xHandle('@Bob_1'), 'Bob_1'); assert.equal(A.xHandle('https://x.com/home'), ''); assert.equal(A.xHandle('hello'), '')
assert.equal(A.pickBotModel([{ name: 'llama3.2:3b', sizeGB: 2 }, { name: 'qwen3:8b', sizeGB: 5.2 }, { name: 'all-minilm:latest', sizeGB: 0.05 }], 20), 'qwen3:8b')
assert.equal(A.pickBotModel([{ name: 'llama3.2:3b', sizeGB: 2 }], 20), '', 'never the smallest model')
assert.equal(A.pickBotModel([{ name: 'qwen3:8b', sizeGB: 5.2 }, { name: 'qwen3:32b', sizeGB: 20 }], 12), 'qwen3:8b', 'must fit')
const dead = async () => { throw new Error('offline') }
const g0 = await A.gather('Scam Hunter', 'https://x.com/angelastarstars', { fetchImpl: dead }); assert.equal(g0.reached, false); assert.equal(g0.sources.length, 0); assert.ok(g0.notes.length)
const fake = async u => { u = String(u); if (u.includes('fxtwitter')) return { ok: true, text: async () => JSON.stringify({ user: { screen_name: 'angelastarstars', name: 'Angela', description: 'Mom, Alabama', followers: 210, following: 300, tweets: 1500, joined: 'Tue Mar 03 2015' } }) }; if (u.includes('duckduckgo')) return { ok: true, text: async () => '' }; return { ok: false, status: 404, text: async () => '' } }
const g1 = await A.gather('Scam Hunter', 'https://x.com/angelastarstars', { fetchImpl: fake }); assert.ok(g1.reached); assert.match(g1.data, /Mom, Alabama/); assert.match(A.botPrompt('Scam Hunter', 'x', g1), /ONLY the data below/)
// A3
const tree = [{ type: 'file', path: 'M-IQ4_XS.gguf', size: 135, lfs: { size: 15e9 } }, { type: 'file', path: 'M-IQ4_XS-imat.gguf', lfs: { size: 15.2e9 } }, { type: 'file', path: 'mmproj-F16.gguf', lfs: { size: 9e8 } }, { type: 'file', path: 'README.md', size: 10 }, { type: 'directory', path: 'x' }]
const fl = A.parseHfTree(tree); assert.equal(fl.length, 2); assert.equal(fl[0].sizeGB, 15); assert.equal(fl[0].quant, 'IQ4_XS'); assert.equal(A.parseHfTree(tree, { includeMmproj: true }).length, 3)
assert.match(A.hfTreeUrl('DavidAU/Qwen3.8-27B-TURBO-Fable-Cold-Fusion-735-882-Heretic-Uncensored-NEO-CODER-MAX-MTP-GGUF'), /\/tree\/main/); assert.throws(() => A.hfTreeUrl('../x'))
// B LAN chat
assert.ok(A.pinOk('123456')); assert.ok(!A.pinOk('12')); assert.ok(!A.pinOk('abcdef'))
const lan = new A.LanChat({ dataDir: dir, chatFn: async m => 'echo: ' + m[m.length - 1].content, port: 18770 + Math.floor(Math.random() * 500) })
await assert.rejects(lan.set({ enabled: true }), /PIN first/)
await lan.set({ enabled: true, pin: '424242' }); const base = 'http://127.0.0.1:' + lan.port
assert.match(await (await fetch(base + '/')).text(), /Enter the PIN/)
assert.equal((await fetch(base + '/login', { method: 'POST', body: JSON.stringify({ pin: '000000' }) })).status, 401)
assert.equal((await fetch(base + '/chat', { method: 'POST', body: '{}' })).status, 401)
const tok = (await (await fetch(base + '/login', { method: 'POST', body: JSON.stringify({ pin: '424242' }) })).json()).token; assert.ok(tok)
const rep = await (await fetch(base + '/chat', { method: 'POST', headers: { authorization: 'Bearer ' + tok }, body: JSON.stringify({ messages: [{ role: 'user', content: 'hi' }] }) })).json(); assert.equal(rep.reply, 'echo: hi')
for (let i = 0; i < 5; i++) await fetch(base + '/login', { method: 'POST', body: JSON.stringify({ pin: '1111111' }) })
assert.equal((await fetch(base + '/login', { method: 'POST', body: JSON.stringify({ pin: '424242' }) })).status, 429, 'locked out after 5 wrong PINs')
assert.ok(!fs.readFileSync(path.join(dir, 'lanchat.json'), 'utf8').includes('424242'), 'PIN is not stored in plain text')
lan.stop()
// B hardware
assert.equal(A.boardFor('2341', '0043'), 'Arduino'); assert.match(A.boardFor('10c4', 'ea60'), /CP210x/); assert.equal(A.boardFor('1d6b', '0002'), '')
const usb = path.join(dir, 'usb'); fs.mkdirSync(path.join(usb, '1-1'), { recursive: true }); fs.writeFileSync(path.join(usb, '1-1', 'idVendor'), '10c4\n'); fs.writeFileSync(path.join(usb, '1-1', 'idProduct'), 'ea60\n'); assert.ok(A.listBoards(usb)[0].esp)
assert.throws(() => A.firmwareBackupCmd({ esp: true }, '/etc/passwd', 'x')); assert.equal(A.firmwareBackupCmd({ esp: true }, '/dev/ttyUSB0', 'f.bin')[1][2], 'read_flash')
assert.equal(A.parseDdRate('268435456 bytes (268 MB, 256 MiB) copied, 0.5 s, 537 MB/s'), 537); assert.equal(A.parseDdRate('copied, 1 s, 1.2 GB/s'), 1200)
const sp = A.driveSpeed(dir, 64); assert.ok(sp.writeMBs > 0 && sp.readMBs > 0 && sp.random4kIOPS > 0, JSON.stringify(sp)); assert.ok(!fs.readdirSync(dir).some(n => n.startsWith('.aime-speedtest')))
assert.ok(Array.isArray(A.gpuLive())); assert.match(A.computeOffer([{ vendor: 'nvidia' }], 'ID=debian').note, /Vulkan/)
// B library
assert.ok(A.gutenbergOk('https://www.gutenberg.org/ebooks/84.epub3.images')); assert.ok(!A.gutenbergOk('http://www.gutenberg.org/ebooks/84.epub3.images')); assert.ok(!A.gutenbergOk('https://evil.org/84.epub'))
assert.equal(A.parseGutendex({ results: [{ id: 84, title: 'Frankenstein', authors: [{ name: 'Shelley, Mary' }], formats: { 'application/epub+zip': 'https://www.gutenberg.org/ebooks/84.epub3.images' } }] })[0].title, 'Frankenstein')
assert.deepEqual(A.zimBase('/l/wikipedia_en_ray-charles_mini_2026-01.zim'), { base: 'wikipedia_en_ray-charles_mini', date: '2026-01' })
assert.equal(A.zimUpdates(['/l/wikipedia_en_ray-charles_mini_2026-01.zim'], [{ url: 'https://lb.download.kiwix.org/zim/wikipedia/wikipedia_en_ray-charles_mini_2026-10.zim', sizeBytes: 5 }, { url: 'https://x/wikipedia_en_ray-charles_maxi_2026-11.zim' }])[0].newer, '2026-10')
// B Ask Cyberdeck
const man = path.join(dir, 'manual'); fs.mkdirSync(man); fs.writeFileSync(path.join(man, 'boot-repair.md'), '# Boot repair\nRun cyberdeck-boot-repair from the Toolkit to fix GRUB.')
const hits = A.searchManual('how do I repair grub', { files: A.manualFiles([man]), manRoot: path.join(dir, 'noman') }); assert.equal(hits.length, 1); assert.match(hits[0].text, /cyberdeck-boot-repair/)
// B MOBI (PalmDOC)
const text = Buffer.from('<html><body><p>Hello MOBI world. Hello MOBI world.</p></body></html>')
const rec0 = Buffer.alloc(16 + 0xf8); rec0.writeUInt16BE(1, 0); rec0.writeUInt32BE(text.length, 4); rec0.writeUInt16BE(1, 8); rec0.writeUInt16BE(4096, 10); rec0.write('MOBI', 16, 'latin1'); rec0.writeUInt32BE(0xe8, 20); rec0.writeUInt32BE(65001, 28)
const hdr = Buffer.alloc(78 + 2 * 8 + 2); hdr.write('Test', 0); hdr.write('BOOKMOBI', 60, 'latin1'); hdr.writeUInt16BE(2, 76); hdr.writeUInt32BE(hdr.length, 78); hdr.writeUInt32BE(hdr.length + rec0.length, 86)
const mf = path.join(dir, 't.mobi'); fs.writeFileSync(mf, Buffer.concat([hdr, rec0, text])); assert.match(A.mobiText(mf).text, /Hello MOBI world/)
assert.equal(A.palmdoc(Buffer.from([0x41, 0xc2])).toString('latin1'), 'A B', 'space+char pair')
const drm = Buffer.from(rec0); drm.writeUInt16BE(2, 12); fs.writeFileSync(mf, Buffer.concat([hdr, drm, text])); assert.throws(() => A.mobiText(mf), /DRM/)
// wiring
const srv = fs.readFileSync(new URL('../src/server.mjs', import.meta.url), 'utf8'); const man2 = fs.readFileSync(new URL('../flatpak/io.github.venuspcs.AIME.yml', import.meta.url), 'utf8')
for (const e of ['/api/paths', '/api/bots/run', '/api/hf/files', '/api/lanchat', '/api/hardware/boards', '/api/hardware/speed', '/api/hardware/repair', '/api/hardware/gpu', '/api/hardware/compute', '/api/ollama/status', '/api/ebooks/search', '/api/nomad/updates', '/api/cyberdeck/ask', '/api/library/book']) assert.ok(srv.includes("'" + e + "'"), e)
assert.ok(!/AIME-Library:create|AIME-Projects:create/.test(man2), 'no folders made in home on launch'); assert.match(srv, /version: '2\.8\.[01234567]'/)
fs.rmSync(dir, { recursive: true, force: true }); console.log('aime_280 ok')
