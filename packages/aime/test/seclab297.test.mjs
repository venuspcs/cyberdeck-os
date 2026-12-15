import assert from 'node:assert/strict'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { spawn } from 'node:child_process'
import * as SL from '../src/seclab.mjs'
import * as KW from '../src/kiwixsrv.mjs'

// ---- Part 2: next steps never repeat the command that was just run
const sV = [{ bin: 'nmap', args: ['-sV', '192.168.1.5'] }]
const sweep = [{ bin: 'nmap', args: ['-sn', '192.168.1.0/24'] }]
assert.ok(SL.isRepeatStep('Run an Nmap scan to verify connectivity and identify potential open ports', sV), '2.9.6 wording is a repeat')
assert.ok(SL.isRepeatStep('Run nmap -sV 192.168.1.5 again to confirm', sV))
assert.ok(SL.isRepeatStep('Scan the host again with nmap', sV))
assert.ok(SL.isRepeatStep('Run a ping sweep of the network', sweep))
assert.ok(!SL.isRepeatStep('Run the default scripts: nmap -sC -p 22,80 192.168.1.5', sV), 'new flag is a different step')
assert.ok(!SL.isRepeatStep('Scan all ports with nmap -p- 192.168.1.5', sV))
assert.ok(!SL.isRepeatStep('Scan one live host: nmap -sV 192.168.1.20', sweep), 'new target')
assert.ok(!SL.isRepeatStep('Use nikto to scan the web server on port 80', sV), 'another tool')
assert.ok(!SL.isRepeatStep('Check the router firewall rules for port 22', sV))
assert.deepEqual(SL.dropRepeatSteps(['Run an Nmap scan to verify connectivity', 'Review the SSH configuration'], sV), ['Review the SSH configuration'])

const obs = '$ nmap -sV 192.168.1.5\nStarting Nmap 7.94\nNmap scan report for router.lan (192.168.1.5)\nHost is up (0.001s latency).\nNot shown: 997 closed tcp ports (conn-refused)\nPORT   STATE SERVICE VERSION\n22/tcp open  ssh     OpenSSH 9.2\n80/tcp open  http    nginx 1.22\nNmap done: 1 IP address (1 host up) scanned in 7.2 seconds\n'
assert.equal(SL.parseNmapHosts(obs)[0].ports.length, 2)
assert.ok(SL.summarizeNmap(obs)[0].includes('open: 22/tcp ssh OpenSSH 9.2, 80/tcp http nginx 1.22'), 'facts unchanged')
const steps = SL.finalNextSteps(['Run an Nmap scan to verify connectivity and identify potential open ports'], sV, obs)
assert.ok(steps.length >= 2 && steps.length <= 3); assert.ok(steps.every(x => !SL.isRepeatStep(x, sV)))
assert.ok(steps.some(x => x.includes('nmap -sC -p 22,80 192.168.1.5')), steps.join(' | '))
assert.ok(!steps.some(x => /nmap -sV 192\.168\.1\.5/.test(x)), 'no re-run of the scan just run')
const sweepObs = 'Nmap scan report for 192.168.1.1\nHost is up (0.0010s latency).\nNmap scan report for printer.lan (192.168.1.7)\nHost is up (0.0050s latency).\nNmap done: 256 IP addresses (2 hosts up) scanned in 2.5 seconds\n'
const s2 = SL.finalNextSteps(['Run a ping sweep to find hosts'], sweep, sweepObs)
assert.deepEqual(s2, ['Look at what one live host is running: nmap -sV 192.168.1.1'])
assert.deepEqual(SL.finalNextSteps(['Check the firewall rules', 'Review the SSH configuration'], sV, obs), ['Check the firewall rules', 'Review the SSH configuration'], 'good model steps are kept as they are')
assert.deepEqual(SL.nmapFollowUps('plain text', sV), [])

// ---- Part 1: whole ZIMs are served to a full browser from 127.0.0.1
assert.equal(KW.bookNameFrom('<link href="/content/my_book_2026-08" type="text/html"/>', '/x/y.zim'), 'my_book_2026-08')
assert.equal(KW.bookNameFrom('', '/x/some_book_2026-01.zim'), 'some_book_2026-01')
assert.equal(KW.viewerUrl(8123, 'a b'), 'http://127.0.0.1:8123/viewer#a%20b')
const args = KW.kiwixArgs('/z/a.zim', 9000, 42)
assert.equal(args[args.indexOf('--address') + 1], '127.0.0.1', 'loopback only'); assert.ok(args.includes('--attachToProcess') && args[args.indexOf('--attachToProcess') + 1] === '42' && args.at(-1) === '/z/a.zim')
assert.equal(KW.findKiwixServe({ AIME_KIWIX_SERVE: '/opt/ks', PATH: '/usr/bin' }, p => p === '/opt/ks'), '/opt/ks')
assert.equal(KW.findKiwixServe({ PATH: '/usr/bin:/opt/bin' }, p => p === '/opt/bin/kiwix-serve'), '/opt/bin/kiwix-serve')
assert.equal(KW.findKiwixServe({ PATH: '' }, () => false), '')
await assert.rejects(() => KW.serveZim('/nope.zim', { bin: '' , startTimeoutMs: 100 }).catch(e => { throw e }), /not part of this install|Could not start/)

// a stand-in server that behaves like kiwix-serve for the pieces AIME uses
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'kw297-'))
const fake = path.join(dir, 'fake-kiwix.mjs')
fs.writeFileSync(fake, "import http from 'node:http'; const a=process.argv; const port=+a[a.indexOf('--port')+1]; const host=a[a.indexOf('--address')+1]; const file=a.at(-1)\n" +
  "http.createServer((q,r)=>{ if(q.url.startsWith('/catalog/v2/entries')){r.setHeader('content-type','application/atom+xml');return r.end('<entry><link href=\"/content/'+file.split('/').pop().replace(/\\.zim$/,'')+'\" type=\"text/html\"/></entry>')} r.end('ok') }).listen(port,host)\n")
const wrapper = path.join(dir, 'kiwix-serve'); fs.writeFileSync(wrapper, '#!/bin/sh\nexec "' + process.execPath + '" "' + fake + '" "$@"\n', { mode: 0o755 })
const r1 = await KW.serveZim('/lib/zim/test_book_2026-08.zim', { bin: wrapper, startTimeoutMs: 8000 })
assert.match(r1.url, /^http:\/\/127\.0\.0\.1:\d+\/viewer#test_book_2026-08$/); assert.equal(r1.name, 'test_book_2026-08')
const got = await fetch('http://127.0.0.1:' + r1.port + '/catalog/v2/entries'); assert.equal(got.status, 200)
const r2 = await KW.serveZim('/lib/zim/test_book_2026-08.zim', { bin: wrapper }); assert.equal(r2.port, r1.port); assert.ok(r2.reused, 'a running server is reused')
const r3 = await KW.serveZim('/lib/zim/other_2026-08.zim', { bin: wrapper, startTimeoutMs: 8000 }); assert.notEqual(r3.port, r1.port)
assert.equal(KW.running_().length, 2)
KW.stopAll(); await new Promise(r => setTimeout(r, 400))
await assert.rejects(() => fetch('http://127.0.0.1:' + r1.port + '/catalog/v2/entries'), 'stopAll ends the servers')
// server wiring: only library ZIMs, POST only, loopback result
const srv = fs.readFileSync(new URL('../src/server.mjs', import.meta.url), 'utf8')
assert.match(srv, /p === '\/api\/zim\/serve' && req\.method === 'POST'[\s\S]{0,200}zimFiles\(\)\.includes\(f\)/)
assert.match(srv, /seclabAnalysis\(model, obsText, \[\{ bin: plan\.bin, args: plan\.args \}\]\)/)
// manifest + GUI wiring
const yml = fs.readFileSync(new URL('../flatpak/io.github.venuspcs.AIME.yml', import.meta.url), 'utf8')
assert.match(yml, /name: kiwix-serve[\s\S]*install -Dm755 kiwix-serve \/app\/bin\/kiwix-serve/); assert.match(yml, /kiwix-tools_linux-x86_64-musl-3\.8\.2\.tar\.gz\n\s+sha256: 6a09e5e0/); assert.match(yml, /kiwix-tools_linux-aarch64-musl-3\.8\.2\.tar\.gz\n\s+sha256: 87292a76/)
const lp = fs.readFileSync(new URL('../desktop/librarypage.py', import.meta.url), 'utf8'); assert.match(lp, /L26\.open_zim_full\(/)
const l26 = fs.readFileSync(new URL('../desktop/library26.py', import.meta.url), 'utf8'); assert.match(l26, /\/api\/zim\/serve/); assert.match(l26, /class ZimWebDialog/); assert.match(l26, /xdg-open/)
fs.rmSync(dir, { recursive: true, force: true })
console.log('ok seclab297 + zim browser')
