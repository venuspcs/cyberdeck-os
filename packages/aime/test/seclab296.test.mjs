// AIME 2.9.6: analysis line-dedupe + repeat cutoff, SF: collapsing, over-claim and port-state guards, library dedupe, ZIM open in place.
import assert from 'node:assert/strict'
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import zlib from 'node:zlib'
import * as SL from '../src/seclab.mjs'
import * as LIB from '../src/library.mjs'
import { zimInfo } from '../src/zim.mjs'

// ---------- the 196x looped analysis from the 2.9.5 test (Dolphin 1B) ----------
const LOOP = 'Check if the web server is running a web application by attempting to access it using a web browser.'
const head = 'The Nmap scan report indicates the host is up.\nTelnet (23/tcp) is open, indicating a potential remote login service.\nThe DNS server (53/tcp) is running dnsmasq 2.90.\nNext steps:\nTry to establish a remote login using Telnet on port 23.\nCheck if the web server is running a web application by attempting to access it on port 80.\n'
const looped = head + Array(196).fill(LOOP).join('\n')
assert.equal(looped.split('\n').filter(l => l === LOOP).length, 196)
const dd = SL.dedupeLines(looped)
assert.equal(dd.split('\n').filter(l => l === LOOP).length, 1, 'a looped line is kept once')
assert.ok(dd.length < 500)
assert.ok(SL.nearDuplicate('Check the web server using a browser.', 'check the web server using a browser'))
assert.ok(!SL.nearDuplicate('Port 53 is open running dnsmasq', 'Port 80 is open running lighttpd'))
// repeat cutoff: feed the looped text in small streaming chunks; it must stop after the line repeats ~2 times
const g = new SL.RepeatGuard(); let fed = 0; for (const ch of looped.match(/.{1,17}/gs)) { fed += ch.length; if (g.push(ch)) break }
assert.ok(g.stopped && g.reason === 'repeat', 'stopped on repeat'); assert.ok(fed < head.length + LOOP.length * 4 + 40, 'cut within ~3 copies, fed=' + fed)
assert.ok(new SL.RepeatGuard({ maxChars: 50 }).push('x'.repeat(60)), 'length cap')
const calm = new SL.RepeatGuard(); for (const ch of head.match(/.{1,17}/gs)) assert.equal(calm.push(ch), false)
// sanitize: no repeats, filtered port is not "open", at most 3 next steps
const obs = '23/tcp   filtered telnet\n53/tcp   open     domain     dnsmasq 2.90\n80/tcp   open     http       lighttpd 1.4.78'
const clean = SL.sanitizeAnalysis(looped + '\nTry to access it with curl.\nOpen the admin page.\nRun a UDP scan too.', obs)
assert.equal(clean.split('\n').filter(l => l.includes('web browser')).length, 1)
assert.ok(!/Telnet \(23\/tcp\) is open/i.test(clean) && /23\/tcp \(telnet\) is filtered \(not open\)/.test(clean), clean)
const nextIdx = clean.split('\n').findIndex(l => /next steps/i.test(l)); assert.ok(clean.split('\n').slice(nextIdx).filter(l => l.startsWith('- ')).length <= 3, clean)
// over-claims after a ping sweep are dropped; real statements survive
const sweep = 'Nmap scan report for router (192.168.12.1)\nHost is up (0.006s latency).\nNmap done: 256 IP addresses (5 hosts up) scanned in 2.4 seconds'
const claim = SL.sanitizeAnalysis('5 hosts are up.\nNo significant vulnerabilities found.\nNo malware detected.\nNo suspicious network activity observed.\nNo potential security risks identified.\nThe network is secure.', sweep)
assert.equal(claim, '- 5 hosts are up.')
assert.ok(SL.sanitizeAnalysis('No vulnerabilities found.', 'VULNERABLE: CVE-2020-1234').includes('vulnerabilities'), 'kept when the tool itself reports them')
assert.ok(SL.analysisPrompt('x').includes('filtered') && SL.analysisPrompt('x').includes('NO claims about vulnerabilities') && SL.ANALYSIS_OPTIONS.num_predict <= 300 && SL.ANALYSIS_OPTIONS.repeat_penalty > 1)


// ---------- facts come from a parser; the model only supplies next steps ----------
const nmapSV = 'Starting Nmap 7.95\nNmap scan report for TMO-G5AR.lan (192.168.12.1)\nHost is up (0.0059s latency).\nNot shown: 996 closed tcp ports (conn-refused)\nPORT     STATE    SERVICE    VERSION\n23/tcp   filtered telnet\n53/tcp   open     domain     dnsmasq 2.90\n80/tcp   open     http       lighttpd 1.4.78\n8080/tcp open     http-proxy\n(raw service fingerprint omitted)\nNmap done: 1 IP address (1 host up) scanned in 12.55 seconds'
const facts = SL.summarizeNmap(nmapSV)
assert.equal(facts.length, 1); assert.match(facts[0], /^TMO-G5AR\.lan \(192\.168\.12\.1\) is up\. open: 53\/tcp domain dnsmasq 2\.90, 80\/tcp http lighttpd 1\.4\.78, 8080\/tcp http-proxy\. filtered: 23\/tcp telnet\. Not shown: 996 closed tcp ports \(conn-refused\)\.$/)
assert.ok(!/23\/tcp telnet[^.]*open/.test(facts[0]) && facts[0].includes('filtered: 23/tcp telnet'), 'filtered stays filtered')
const sweepFacts = SL.summarizeNmap(sweep + '\nNmap scan report for box.lan (192.168.12.113)\nHost is up (0.01s latency).')
assert.ok(/6|5 hosts up/.test(sweepFacts[0]) && /^Hosts up: router \(192\.168\.12\.1\), box\.lan/.test(sweepFacts[1]), sweepFacts.join('|'))
assert.ok(sweepFacts.join(' ').toLowerCase().indexOf('vulnerab') < 0 && !/malware|suspicious/i.test(sweepFacts.join(' ')))
assert.equal(SL.summarizeNmap('Failed to resolve "nope".'), null)
const steps = SL.extractNextSteps('Next steps:\n' + looped + '\nNo vulnerabilities were found.\n1. Run nmap -sC -sV -p 53,80,8080 192.168.12.1 for default scripts.\n2. Check the router admin page on port 80.\n3. Try a UDP scan of the top 100 ports.\n4. Fourth item is dropped.')
assert.ok(steps.length <= 3 && new Set(steps).size === steps.length && !steps.some(x => /vulnerabilit/i.test(x)), JSON.stringify(steps))
assert.ok(SL.nextStepsPrompt(facts).includes('at most 3') && !SL.nextStepsPrompt(facts).includes('RUN:') === false)
assert.ok(SL.ANALYSIS_OPTIONS.repeat_penalty > 1 && SL.ANALYSIS_OPTIONS.repeat_penalty <= 1.15)

// ---------- SF: fingerprint collapsing ----------
const raw = 'PORT     STATE SERVICE\n8080/tcp open  http-proxy?\n1 service unrecognized despite returning data. If you know the service/version, please submit the following fingerprint at https://nmap.org/cgi-bin/submit.cgi?new-service :\nSF-Port8080-TCP:V=7.95%I=7%D=12/14%Time=1\nSF:r\\nDate:\\x20Mon\nSF:TPOptions,52,"HTTP/1.0\\x20404")%r(RTSPRequest,54,"HTTP/1.1")\nSF:\\x20GMT\\r\\n\\r\\n")\n==============NEXT SERVICE FINGERPRINT (SUBMIT INDIVIDUALLY)==============\nSF-Port9999-TCP:V=7.95\nSF:abc\nService detection performed.\nNmap done: 1 IP address (1 host up)'
const col = SL.collapseFingerprints(raw)
assert.ok(!/SF:|SF-Port/.test(col)); assert.equal(col.split('\n').filter(l => l === '(raw service fingerprint omitted)').length, 1)
assert.ok(col.includes('8080/tcp open  http-proxy?') && col.includes('Nmap done') && col.includes('Service detection performed.'))
assert.equal(col.split("\n").length, 5, col)
// line breaks survive: tool output is fenced
const fenced = SL.fenceOutput('a\nb\n')
assert.equal(fenced, '\x60\x60\x60\na\nb\n\x60\x60\x60\n'); assert.ok(!SL.fenceOutput('x\x60\x60\x60y').slice(4).includes('\x60\x60\x60y'))

// ---------- library: one entry per real file, symlink loops ----------
const root = fs.mkdtempSync(path.join(os.tmpdir(), 'aime296-'))
const lib = path.join(root, 'library'); fs.mkdirSync(path.join(lib, 'zim'), { recursive: true }); fs.mkdirSync(path.join(lib, 'storage_backup', 'zim'), { recursive: true }); fs.mkdirSync(path.join(lib, 'backup', 'Downloads', 'Kiwix'), { recursive: true })
const big = Buffer.alloc(3000, 7), small = Buffer.alloc(40, 1)
fs.writeFileSync(path.join(lib, 'zim', 'nhs.uk_medicines.zim'), big); fs.writeFileSync(path.join(lib, 'zim', 'other.zim'), small)
fs.writeFileSync(path.join(lib, 'storage_backup', 'zim', 'nhs.uk_medicines.zim'), big)       // copy in a backup tree
fs.writeFileSync(path.join(lib, 'backup', 'Downloads', 'Kiwix', 'nhs.uk_medicines.zim'), big)  // copy in a download folder
fs.writeFileSync(path.join(lib, 'zim', 'readme.txt'), 'x'.repeat(100)); fs.mkdirSync(path.join(lib, 'notes')); fs.writeFileSync(path.join(lib, 'notes', 'readme.txt'), 'y'.repeat(100)); fs.utimesSync(path.join(lib, 'notes', 'readme.txt'), new Date('2020-01-01'), new Date('2020-01-01'))
fs.symlinkSync(lib, path.join(lib, 'library'))                  // library/library -> library (the loop on the Cyberdeck)
fs.symlinkSync(lib, path.join(lib, 'storage_backup', 'library'))
fs.symlinkSync(path.join(lib, 'zim', 'other.zim'), path.join(lib, 'zim-alias.zim'))   // same inode, other name
const ix = LIB.scanLibrary([lib], { resolve: r => r })
const zims = ix.items.filter(i => i.k === 'zim')
assert.deepEqual(zims.map(i => path.basename(i.p)).sort(), ['nhs.uk_medicines.zim', 'other.zim'], 'one entry per real file: ' + zims.map(i => i.p).join(', '))
assert.equal(zims.find(i => i.p.endsWith('nhs.uk_medicines.zim')).p, path.join(lib, 'zim', 'nhs.uk_medicines.zim'), 'prefers the main library/zim copy')
assert.ok(!ix.items.some(i => i.p.includes('/library/library/')), 'no entry through the library/library loop')
assert.equal(ix.items.filter(i => i.k === 'kb').length, 2, 'notes with the same name and size but a different modified time are different files') 
assert.equal(ix.version, 2); assert.ok(ix.removedDuplicates >= 3); assert.equal(LIB.staleIndex({ scannedAt: Date.now(), version: 1 }), true); assert.equal(LIB.staleIndex({ scannedAt: Date.now(), version: 2 }), false)
// the same file seen through a portal-style path ranks lower than the real path
assert.ok(LIB.rankPath('/run/user/1000/doc/deeec003/library/zim/a.zim') > LIB.rankPath('/library/zim/a.zim')); assert.ok(LIB.rankPath('/library/library/zim/a.zim') > LIB.rankPath('/library/zim/a.zim'))
// portal root -> real host folder only when it lists the same entries
const listOf = { '/run/user/1000/doc/deeec003/library': ['zim', 'books'], '/library': ['zim', 'books'], '/run/user/1000/doc/abc/other': ['a'], '/other': ['b'] }
const fake = d => listOf[d] || null
assert.equal(LIB.resolveRoot('/run/user/1000/doc/deeec003/library', { list: fake }), '/library')
assert.equal(LIB.resolveRoot('/run/user/1000/doc/abc/other', { list: fake }), '/run/user/1000/doc/abc/other')
assert.equal(LIB.resolveRoot('/home/x/Books', { list: fake }), '/home/x/Books')

// ---------- ZIM opens in place: header + home page only ----------
const blobs = [Buffer.from('<html><body><h1>Welcome</h1><p>home</p></body></html>')]
const offs = Buffer.alloc(8); offs.writeUInt32LE(8, 0); offs.writeUInt32LE(8 + blobs[0].length, 4)
const cluster = Buffer.concat([Buffer.from([5]), zlib.zstdCompressSync(Buffer.concat([offs, blobs[0]]))])
const ent = Buffer.concat([(() => { const h = Buffer.alloc(16); h[3] = 67; return h })(), Buffer.from('index.html\0Welcome\0')])
const mime = Buffer.from('text/html\0\0'), mimePos = 80, urlPos = mimePos + mime.length, titlePos = urlPos + 8, dpos = titlePos + 4, clPtr = dpos + ent.length, clPos = clPtr + 8, ck = clPos + cluster.length
const h = Buffer.alloc(80); h.writeUInt32LE(72173914, 0); h.writeUInt16LE(6, 4); h.writeUInt16LE(1, 6); h.writeUInt32LE(1, 24); h.writeUInt32LE(1, 28)
h.writeBigUInt64LE(BigInt(urlPos), 32); h.writeBigUInt64LE(BigInt(titlePos), 40); h.writeBigUInt64LE(BigInt(clPtr), 48); h.writeBigUInt64LE(BigInt(mimePos), 56); h.writeUInt32LE(0, 64); h.writeBigUInt64LE(BigInt(ck), 72)
const up = Buffer.alloc(8); up.writeBigUInt64LE(BigInt(dpos), 0); const tp = Buffer.alloc(4); const cp = Buffer.alloc(8); cp.writeBigUInt64LE(BigInt(clPos), 0)
const zf = path.join(root, 'tiny.zim'); fs.writeFileSync(zf, Buffer.concat([h, mime, up, tp, ent, cp, cluster, Buffer.alloc(16)]))
const info = zimInfo(zf)
assert.equal(info.name, 'tiny.zim'); assert.equal(info.articles, 1); assert.equal(info.mainPath, 'index.html'); assert.ok(info.mainHtml.includes('Welcome'))
// the reader never reads the whole file: count bytes requested by reading a sparse "huge" ZIM
const sparse = path.join(root, 'huge.zim'); fs.copyFileSync(zf, sparse); fs.truncateSync(sparse, 5 * 1024 * 1024 * 1024)   // 5 GB sparse file, instant
const t0 = Date.now(); const big1 = zimInfo(sparse); assert.ok(Date.now() - t0 < 2000 && big1.size === 5 * 1024 * 1024 * 1024, 'opens a 5 GB file in place without reading it'); 
// source checks: the Library double-click opens the in-app viewer for a whole ZIM and the service exposes /api/zim/open
const gui = fs.readFileSync(new URL('../desktop/librarypage.py', import.meta.url), 'utf8'), srv = fs.readFileSync(new URL('../src/server.mjs', import.meta.url), 'utf8')
assert.match(gui, /open_zim_full\(self, self\.http, self\.bg, self\.open_external, p/); assert.match(srv, /\/api\/zim\/open/); assert.match(srv, /if \(!zimFiles\(\)\.includes\(f\)\)/)
fs.rmSync(root, { recursive: true, force: true })
console.log('seclab/library 2.9.6 checks passed')
