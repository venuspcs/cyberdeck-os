// AIME 2.8.5: add-ons downloaded in the app, security check (own gear), ZIM full-text, maps, images, browser agent.
import assert from 'node:assert/strict'
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import * as ADD from '../src/addons.mjs'
import * as EX from '../src/extras.mjs'
const HERE = path.dirname(fileURLToPath(import.meta.url))
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'aime285-'))

// catalog: every big piece is a download, pinned https, nothing bundled
for (const a of ADD.catalog('x86_64')) for (const u of a.urls) assert.match(u, /^https:\/\//)
assert.ok(!ADD.catalog('aarch64').some(a => a.for === 'images'), 'image making is hidden on ARM (2.8.7)')
assert.match(ADD.catalog('aarch64').find(a => a.id === 'kiwix-tools').urls[0], /aarch64/)
assert.equal(ADD.tooBig(10e9, 5e9), true); assert.equal(ADD.tooBig(1e9, 5e9), false); assert.equal(ADD.tooBig(0, 5e9), false)

// fake server: HEAD gives size, GET streams bytes
const body = Buffer.from('GGUF' + 'x'.repeat(5000))
const fake = (data, { slow = false } = {}) => async (u, o = {}) => ({ ok: true, status: 200, headers: new Map([['content-length', String(data.length)]]), body: (async function* () { for (let i = 0; i < data.length; i += 1000) { if (o.signal?.aborted) throw new Error('aborted'); if (slow) await new Promise(r => setTimeout(r, 40)); yield data.subarray(i, i + 1000) } })() })
await assert.rejects(ADD.download('', 'sd-model', { fetchImpl: fake(body) }), /save folder/, 'never without a chosen save folder')
{ const st = await ADD.download(tmp, 'sd-model', { fetchImpl: fake(body), arch: 'x86_64' }); assert.equal(st.error, ''); assert.ok(st.done); assert.equal(st.got, body.length)
  const m = ADD.installed(tmp, 'sd-model'); assert.ok(m.file.startsWith(tmp)); assert.equal(fs.readFileSync(m.file).length, body.length); assert.ok(!fs.existsSync(path.join(tmp, 'sd-model.part'))) }
// tar add-on: extracts and finds the program
{ const src = fs.mkdtempSync(path.join(os.tmpdir(), 'aime285src-')); fs.mkdirSync(path.join(src, 'kiwix-tools_x')); fs.writeFileSync(path.join(src, 'kiwix-tools_x', 'kiwix-search'), '#!/bin/sh\necho A/Water_purification\necho A/Boiling\n')
  execFileSync('tar', ['-czf', path.join(src, 't.tgz'), '-C', src, 'kiwix-tools_x']); const tgz = fs.readFileSync(path.join(src, 't.tgz'))
  const st = await ADD.download(tmp, 'kiwix-tools', { fetchImpl: fake(tgz), arch: 'x86_64' }); assert.equal(st.error, ''); const bin = ADD.binPath(tmp, 'kiwix-tools'); assert.ok(bin.endsWith('kiwix-search')); assert.ok(fs.statSync(bin).mode & 0o100, 'made runnable')
  const res = await EX.zimFulltext(bin, ['/x/a.zim'], 'water'); assert.deepEqual(res.map(r => r.path), ['A/Water_purification', 'A/Boiling']) }
// too big stops before writing; cancel deletes the partial
{ const tiny = fs.mkdtempSync(path.join(os.tmpdir(), 'aime285tb-')); const big = { ok: true, headers: new Map([['content-length', String(1e15)]]), body: (async function* () {})() }
  const st = await ADD.download(tiny, 'sd-model', { fetchImpl: async () => big, arch: 'x86_64' }); assert.match(st.error, /too big/); assert.ok(!ADD.installed(tiny, 'sd-model')) }
{ const p = ADD.download(tmp, 'map-viewer', { fetchImpl: fake(Buffer.alloc(200000), { slow: true }), arch: 'x86_64' }); await new Promise(r => setTimeout(r, 150)); assert.equal(ADD.cancel('map-viewer'), true); const st = await p; assert.equal(st.error, 'cancelled'); assert.ok(!fs.existsSync(path.join(tmp, 'map-viewer.part'))); assert.ok(!ADD.installed(tmp, 'map-viewer')) }
{ const l = await ADD.list(tmp, { sizes: false }); assert.equal(l.addons.find(a => a.id === 'sd-model').installed, true); assert.equal(ADD.remove(tmp, 'sd-model'), true); assert.equal(ADD.installed(tmp, 'sd-model'), null) }

// security check: own machine + private LAN only
const ss = 'tcp   LISTEN 0 4096 0.0.0.0:11434 0.0.0.0:*\ntcp LISTEN 0 128 127.0.0.1:631 0.0.0.0:*\ntcp LISTEN 0 50 [::]:22 [::]:*\nudp UNCONN 0 0 *:5353 *:*'
const L = EX.parseSs(ss); assert.equal(L.length, 4); assert.deepEqual(L.filter(x => x.everyone).map(x => x.port), [11434, 22, 5353])
assert.equal(EX.auditSshd('PermitRootLogin yes\nPasswordAuthentication yes').length, 2); assert.equal(EX.auditSshd('PermitRootLogin no\nPasswordAuthentication no').length, 0)
assert.equal(EX.privateCidr('192.' + '168.1.0/24'), true); assert.equal(EX.privateCidr('8.8.8.0/24'), false); assert.equal(EX.privateCidr('172.' + '40.0.0/16'), false)
assert.throws(() => EX.hostsOf('8.8.8.0/24'), /only private/); assert.equal(EX.hostsOf('10.' + '0.5.0/16').length, 254, 'cut to own /24')
{ const found = await EX.lanScan('192.' + '168.7.0/24', { ports: [22, 445], probe: async (h, p) => h.endsWith('.9') && p === 445 }); assert.deepEqual(found, [{ host: '192.' + '168.7.9', open: [445], risky: ['445 ' + EX.RISKY[445]] }]) }
{ const hostRun = c => c === 'ss' ? { ok: true, out: ss } : { ok: true, out: 'PermitRootLogin yes' }
  const r = await EX.securityCheck({ hostRun, ufwState: () => 'inactive', lanSubnets: () => ['192.' + '168.7.0/24'], lan: true, probe: async () => false })
  assert.ok(r.findings.some(f => /11434/.test(f.text))); assert.ok(r.findings.some(f => /firewall/.test(f.text))); assert.ok(r.findings.some(f => /root/.test(f.text))); assert.match(r.scope, /own local network/)
  const ctl = new AbortController(); ctl.abort(); await assert.rejects(EX.securityCheck({ hostRun, ufwState: () => 'active', lanSubnets: () => ['10.' + '1.1.0/24'], lan: true, signal: ctl.signal, probe: async () => false }), /cancelled/) }

// maps
assert.equal(EX.parseDryRun('... the extract will have an archive size of 51.2 MB'), 51200000); assert.equal(EX.parseDryRun('nothing'), 0)
assert.ok(EX.REGIONS.every(r => EX.okBbox(r.bbox))); assert.equal(EX.okBbox([10, 10, 5, 20]), false)
assert.equal(EX.safeName('../../etc/passwd'), 'etc-passwd'); assert.match(EX.viewerHtml("baldwin-al"), /\/maps\/file\/"\+NAME\+"\.pmtiles/); assert.match(EX.viewerHtml("baldwin-al"), /const NAME="baldwin-al"/); assert.match(EX.viewerHtml('x'), /maps\/lib\/maplibre-gl\.js/)
// images
assert.equal(ADD.catalog('x86_64').find(a => a.id === 'sd-engine').bin, 'sd-cli')
assert.deepEqual(EX.sdArgs('/m.gguf', 'a barn', '/o.png', { steps: 999 }).slice(0, 8), ['-m', '/m.gguf', '-p', 'a barn', '-o', '/o.png', '--steps', '50'])
// browser agent
assert.deepEqual(EX.parseAction('{"do":"open","url":"https://weather.gov"}'), { do: 'open', url: 'https://weather.gov' }); assert.equal(EX.parseAction('{"do":"open","url":"file:///etc/passwd"}').do, 'done')
assert.deepEqual(EX.parseAction('ok {"do":"type","n":"4","text":"Robertsdale","enter":true}'), { do: 'type', n: 4, text: 'Robertsdale', enter: true }); assert.equal(EX.parseAction('no json').do, 'done')
assert.match(EX.browserMessages('find weather', { url: 'u', elements: [{ n: 1, tag: 'a', text: 'Forecast' }] })[1].content, /\[1\] a Forecast/); assert.match(EX.BROWSER_SYSTEM, /Never type passwords/)
// server
const srv = fs.readFileSync(path.join(HERE, '../src/server.mjs'), 'utf8')
for (const r of ["'/api/addons'", "'/api/addons/download'", "'/api/addons/cancel'", "'/api/security/scan'", "'/api/zim/fulltext'", "'/api/maps/extract'", "'/api/image/make'", "'/api/browser/step'", "p.startsWith('/maps/') && req.method === 'GET' && req.aimeSameUser === true"]) assert.ok(srv.includes(r), r)
assert.ok(srv.includes("path.join(SAVE, 'Addons')") && !/homedir\(\)[^\n]*Addons/.test(srv), 'add-ons live in the save folder')
const man = fs.readFileSync(path.join(HERE, '../flatpak/io.github.venuspcs.AIME.yml'), 'utf8'); assert.ok(!/stable-diffusion|kiwix-tools|pmtiles|maplibre/.test(man), 'nothing large bundled')
fs.rmSync(tmp, { recursive: true, force: true })
console.log('aime_285 ok')
