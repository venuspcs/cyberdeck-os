import assert from 'node:assert/strict'
import * as SL from '../src/seclab.mjs'
import { hostRunAsync } from '../src/aime28.mjs'
const inst = new Set(['nmap', 'fping', 'whois'])
const run = t => SL.directRunPlan(t, inst)
// direct-run detection
for (const [t, args] of [['nmap -sn 192.168.12.0/24', ['-sn', '192.168.12.0/24']], ['nmap -sV 192.168.12.1', ['-sV', '192.168.12.1']], ['nmap -p- -T4 192.168.12.1', ['-p-', '-T4', '192.168.12.1']]]) {
  const p = run(t); assert.equal(p.kind, 'run', t); assert.equal(p.bin, 'nmap'); assert.deepEqual(p.args, args)
}
assert.equal(run('RUN: nmap -sn 10.0.0.0/24').kind, 'run')
// blocked: non-tool, metacharacters, missing binary
let p = run('ping 8.8.8.8'); assert.equal(p.kind, 'blocked'); assert.match(p.reason, /not a Test Suite tool/)
p = run('nmap 192.168.12.1; rm -rf /'); assert.equal(p.kind, 'blocked'); assert.match(p.reason, /unsafe arguments/)
p = run('nmap $(id) 1.2.3.4'); assert.equal(p.kind, 'blocked')
p = run('nmap ../../etc 1.2.3.4'); assert.equal(p.kind, 'blocked')
p = SL.directRunPlan('masscan 10.0.0.0/24 -p80', inst); assert.equal(p.kind, 'blocked'); assert.match(p.reason, /not installed/)
p = run('rm -rf /'); assert.equal(p.kind, 'blocked')
// plain-language requests are NOT direct runs
for (const t of ['ping sweep my network', 'nmap scan my router', 'scan my network', 'what is on my network?', 'explain how nmap works']) assert.equal(run(t).kind, 'none', t)
// sweep intent
for (const t of ['ping sweep my network', 'Ping sweep my network.', 'who is on my network?', 'scan my network', 'discover live hosts']) assert.ok(SL.wantsSubnetSweep(t), t)
for (const t of ['scan my router for open ports', 'scan my network for vulnerabilities', 'what is nmap', 'nmap -sn 1.2.3.4']) assert.ok(!SL.wantsSubnetSweep(t), t)
// subnet detection
assert.equal(SL.localSweepTarget({ lo: [{ family: 'IPv4', internal: true, address: '127.0.0.1' }], eth0: [{ family: 'IPv4', internal: false, address: '192.168.12.50' }], docker0: [{ family: 'IPv4', internal: false, address: '172.17.0.1' }] }), '192.168.12.0/24')
assert.equal(SL.localSweepTarget({ lo: [] }), '')
// fabrication guard: the exact 2.9.4 fake output, and others
const fake = 'Nmap version 6.45.0 running on Linux. Nmap is scanning 192.168.12.0/24 from host 192.168.12.1, starting now. Nmap done scanning 192.168.12.0/24 in 0.001 seconds. 3 hosts reported.'
assert.ok(SL.looksFabricated(fake))
for (const t of ['64 bytes from 8.8.8.8: icmp_seq=1 ttl=117', 'PORT   STATE SERVICE\n22/tcp open ssh', 'Nmap scan report for router (192.168.12.1)\nHost is up', '5 hosts up']) assert.ok(SL.looksFabricated(t), t)
assert.ok(!SL.looksFabricated('To find live hosts, run nmap -sn on your subnet. I did not run it.'))
assert.ok(!SL.looksFabricated('Nmap done: 256 IP addresses (3 hosts up)', 'Nmap done: 256 IP addresses (3 hosts up) scanned'))   // real output may contain it
// existing safety rules unchanged
assert.deepEqual(SL.safeArgs('-sV -p- -T4 192.168.12.1'), ['-sV', '-p-', '-T4', '192.168.12.1'])
assert.equal(SL.safeArgs('a; rm'), null)
// non-blocking host run: the event loop keeps ticking while a command runs
let ticks = 0; const iv = setInterval(() => { ticks++ }, 50)
const r = await hostRunAsync('sh', ['-c', 'sleep 0.5; echo hi'], { timeout: 5000 })
clearInterval(iv)
assert.equal(r.ok, true); assert.equal(r.out.trim(), 'hi'); assert.ok(ticks >= 6, 'event loop was blocked, ticks=' + ticks)
const t = await hostRunAsync('sh', ['-c', 'sleep 5'], { timeout: 300 }); assert.equal(t.ok, false); assert.match(t.err, /timed out/)
const det = await SL.detectInstalledToolsAsync(hostRunAsync); assert.ok(Array.isArray(det))
console.log('seclab 2.9.5 checks passed (' + det.length + ' test-suite tools on this box)')
