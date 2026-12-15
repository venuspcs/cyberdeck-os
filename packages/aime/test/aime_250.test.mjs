// AIME 2.5.0: offline library, fast storage, role peers, capabilities, version.
import assert from 'node:assert/strict'
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'
import * as L from '../src/library.mjs'
import * as F from '../src/faststore.mjs'
import * as R from '../src/roles.mjs'
import { CAPABILITIES, capabilitySummary } from '../src/capabilities.mjs'

// library
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'aime250-'))
for (const f of ['music/Johnny_Cash - Hurt.mp3', 'video/Water Purification 101.mp4', 'calibre/Author/Where There Is No Doctor.epub', 'zim/wikipedia_en_medicine_maxi.zim', 'notes/first-aid.md', 'logs/server.log', 'qdrant/x.md', 'maps/alabama.osm.pbf', '.hidden/secret.mp3'])
  { fs.mkdirSync(path.join(dir, path.dirname(f)), { recursive: true }); fs.writeFileSync(path.join(dir, f), f.endsWith('.md') ? '# First aid\nFor a tourniquet, place it 2-3 inches above the wound.\n' : 'x'.repeat(32)) }
assert.equal(L.kindOf('a.MP3'), 'music'); assert.equal(L.kindOf('b.osm.pbf'), 'map'); assert.equal(L.kindOf('c.exe'), null)
const ix = L.scanLibrary([dir])
assert.equal(ix.items.length, 6, 'skips logs, qdrant and hidden folders')
assert.deepEqual(ix.counts, { music: 1, video: 1, ebook: 1, zim: 1, kb: 1, map: 1 })
assert.equal(L.searchLibrary(ix, 'no doctor')[0].k, 'ebook')
assert.equal(L.searchLibrary(ix, 'hurt', { kind: 'music' }).length, 1)
assert.equal(L.searchLibrary(ix, 'hurt', { kind: 'video' }).length, 0)
assert.equal(L.searchLibrary(ix, 'zzzz').length, 0)
assert.match(L.snippet(path.join(dir, 'notes/first-aid.md'), 'tourniquet'), /tourniquet/)
assert.ok(L.wantsLibrary('/library first aid')); assert.ok(L.wantsLibrary('what ebooks do I have in my library')); assert.ok(!L.wantsLibrary('write a python script'))
assert.equal(L.stripLibraryCommand('/library: water'), 'water')
assert.match(L.libraryBlock('nothing', []), /no matching items/)
assert.match(L.libraryBlock('aid', L.searchLibrary(ix, 'first aid')), /first-aid\.md[\s\S]*tourniquet/)
const xml = '<rss><channel><item><title>Tourniquet</title><link>/content/wiki/A/Tourniquet</link><description>A &lt;b&gt;tourniquet&lt;/b&gt; is a device</description><book><title>Medicine</title></book></item></channel></rss>'
const zh = L.parseKiwixXml(xml); assert.equal(zh[0].title, 'Tourniquet'); assert.match(zh[0].text, /tourniquet is a device/)
const zr = await L.kiwixSearch('http://kiwix:8090', 'tourniquet', { fetchImpl: async () => ({ ok: true, text: async () => xml }) })
assert.equal(zr[0].link, 'http://kiwix:8090/content/wiki/A/Tourniquet')
assert.deepEqual(await L.kiwixSearch('http://kiwix:8090', 'x', { fetchImpl: async () => { throw new Error('down') } }), [])
const f = path.join(dir, 'ix.json'); L.saveIndex(f, ix); assert.equal(L.loadIndex(f).items.length, 6); assert.ok(!L.staleIndex(ix)); assert.ok(L.staleIndex(null))

// fast storage
assert.equal(F.classifyDrive({ name: 'nvme0n1', model: 'INTEL MEMPEK1W016GA' }), 'optane')
assert.equal(F.classifyDrive({ name: 'nvme1n1', model: 'Intel Optane SSD 905P' }), 'optane')
assert.equal(F.classifyDrive({ name: 'nvme0n1', model: 'Seagate FireCuda 530' }), 'nvme')
assert.equal(F.classifyDrive({ name: 'sda', rotational: true, model: 'ST4000DX005' }), 'hdd')
assert.equal(F.classifyDrive({ name: 'sdb', rotational: false, model: 'Samsung 870' }), 'ssd')
assert.equal(F.baseDevice('/dev/nvme0n1p4'), 'nvme0n1'); assert.equal(F.baseDevice('/dev/sda2'), 'sda')
// fake /sys
const sys = path.join(dir, 'sys'); const mk = (n, rot, model, size) => { fs.mkdirSync(path.join(sys, n, 'queue'), { recursive: true }); fs.mkdirSync(path.join(sys, n, 'device'), { recursive: true }); fs.writeFileSync(path.join(sys, n, 'queue/rotational'), rot); fs.writeFileSync(path.join(sys, n, 'device/model'), model); fs.writeFileSync(path.join(sys, n, 'size'), String(size)); fs.writeFileSync(path.join(sys, n, 'removable'), '0') }
mk('nvme0n1', '0', 'Seagate FireCuda 530', 3907029168); mk('sda', '1', 'ST4000DX005', 7814037168); mk('nvme1n1', '0', 'INTEL SSDPE21D280GA', 547002288); mk('zram0', '0', '', 100); mk('loop0', '0', '', 100)
const mounts = path.join(dir, 'mounts'); fs.writeFileSync(mounts, '/dev/nvme0n1p4 /data btrfs rw 0 0\n/dev/sda1 /media/backup ext4 rw 0 0\n/dev/nvme1n1p1 /mnt/optane ext4 rw 0 0\n')
const drives = F.listDrives({ sys, mounts })
assert.deepEqual(drives.map(d => d.kind), ['optane', 'nvme', 'hdd'])
assert.equal(F.fastestDrive(drives).name, 'nvme1n1')
assert.equal(F.driveForPath('/data/u/.ollama/models', drives).kind, 'nvme')
assert.equal(F.driveForPath('/media/backup/ollama', drives).kind, 'hdd')
// plans (RTX 3060 Ti 8 GB, 32 GB RAM)
assert.equal(F.planModel({ sizeGB: 5, vramGB: 8, ramGB: 28 }).mode, 'gpu')
assert.equal(F.planModel({ sizeGB: 18, vramGB: 8, ramGB: 28 }).mode, 'split')
const moe = F.planModel({ sizeGB: 60, moe: true, activeGB: 5, vramGB: 8, ramGB: 28, drive: 'optane', cacheDir: '/c' })
assert.equal(moe.mode, 'moe-stream'); assert.ok(moe.llamaArgs.includes('-ot')); assert.ok(moe.llamaArgs.includes('--slot-save-path'))
assert.equal(F.planModel({ sizeGB: 60, moe: true, activeGB: 5, vramGB: 8, ramGB: 28, drive: 'hdd' }).mode, 'too-big')
assert.equal(F.planModel({ sizeGB: 70, vramGB: 8, ramGB: 28, drive: 'nvme' }).mode, 'mmap-stream')
assert.equal(F.planModel({ sizeGB: 400, vramGB: 8, ramGB: 28, drive: 'nvme' }).runs, false)
assert.deepEqual(F.moeFromName('qwen3:30b-a3b'), { totalB: 30, activeB: 3 }); assert.deepEqual(F.moeFromName('Qwen4-35B-A3B-GGUF'), { totalB: 35, activeB: 3 }); assert.equal(F.moeFromName('llama3.1:8b'), null)
const cdir = path.join(dir, 'cache'); F.saveChat(cdir, 'chat/1', { model: 'qwen3:8b', messages: [{ role: 'user', content: 'hi' }] })
assert.equal(F.loadChat(cdir, 'chat/1').messages[0].content, 'hi'); assert.equal(F.cacheStats(cdir).files, 1)
F.saveChat(cdir, 'two', { messages: Array(200).fill({ role: 'user', content: 'x'.repeat(100) }) })
assert.ok(F.pruneCache(cdir, 1) >= 1); assert.equal(F.clearCache(cdir) >= 0, true); assert.equal(F.cacheStats(cdir).files, 0)

// roles / ARM64
assert.deepEqual(R.archInfo('arm64'), { arch: 'arm64', flatpakArch: 'aarch64' }); assert.equal(R.archInfo('x64').flatpakArch, 'x86_64')
assert.equal(R.roleForTask('write a python script'), 'coder'); assert.equal(R.roleForTask('review this code for security'), 'reviewer'); assert.equal(R.roleForTask('search my library for maps'), 'library')
assert.ok(R.defaultRoles({ ramGB: 8, arch: 'arm64' }).includes('library')); assert.ok(R.defaultRoles({ ramGB: 32, vramGB: 8 }).includes('coder'))
assert.deepEqual(R.nodeRoles({ roles: ['tester', 'bogus'] }), ['tester'])
const peers = [{ name: 'j1', roles: ['library'], busy: true, load: 0.1 }, { name: 'j2', roles: ['library'], load: 1.2 }, { name: 'rig', roles: ['coder'] }]
assert.equal(R.pickPeerForRole('library', peers).name, 'j2'); assert.equal(R.pickPeerForRole('vision', peers), null)
assert.equal(R.jetsonPlan().length, 4); assert.ok(R.jetsonPlan().every(n => n.arch === 'aarch64'))
// capabilities
const s = capabilitySummary(); assert.equal(s.total, CAPABILITIES.length); assert.ok(CAPABILITIES.some(c => c.replaces === 'Artex') && CAPABILITIES.some(c => c.replaces === 'REA'))

// wiring and version
const here = p => fs.readFileSync(new URL(p, import.meta.url), 'utf8')
const srv = here('../src/server.mjs')
for (const ep of ['/api/library', '/api/library/scan', '/api/library/roots', '/api/storage', '/api/storage/plan', '/api/cache/clear', '/api/capabilities', '/api/roles']) assert.ok(srv.includes("'" + ep + "'"), ep)
assert.match(srv, /version: '2\.[678]\.[012345678]'/); assert.match(srv, /withLibrary\(withMemory\(CHAT_SYSTEM, notes\), libBlock\)/)
assert.ok(['2.5.0','2.6.0','2.6.1','2.7.0','2.7.1','2.8.0','2.8.1','2.8.3','2.8.4','2.8.5','2.8.6','2.9.3','2.9.4','2.9.5','2.9.6','3.0.0'].includes(JSON.parse(here('../package.json')).version))
const man = here('../flatpak/io.github.venuspcs.AIME.yml'); assert.match(man, /--filesystem=\/library:ro/); assert.ok(!/--filesystem=\/library(:rw)?\s*$/m.test(man), 'library is read-only')
assert.ok(!/--filesystem=(host|home)(\s|$)/m.test(man), 'no host/home access')
assert.ok(!man.split('\n').filter(l => /^\s*url:/.test(l)).some(l => /x86_64|amd64/.test(l)), 'manifest has no x86-only sources (ARM64 builds possible)')
assert.match(here('../flatpak/io.github.venuspcs.AIME.metainfo.xml'), /release version="2\.5\.0"[^>]*type="development"/)
fs.rmSync(dir, { recursive: true, force: true })
console.log('aime_250 ok')
