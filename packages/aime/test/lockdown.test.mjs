// One test per security fix that does not need the desktop toolkit.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import http from 'node:http'
import { spawn, spawnSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { createHash } from 'node:crypto'

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..')
const rd = f => fs.readFileSync(path.join(ROOT, f), 'utf8')
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'aime-lock-'))
process.env.AIME_TEST = '1'
process.env.AIME_CONFIG_DIR = path.join(tmp, 'cfg-unit')
process.env.AIME_DATA_DIR = path.join(tmp, 'data')
fs.mkdirSync(process.env.AIME_CONFIG_DIR, { recursive: true })

const g = await import('../src/guard.mjs')
const { peerHeaders, peerFetch } = await import('../src/peerlink.mjs')
const { loadGlobal } = await import('../src/config.mjs')
const { isAdminTask, isolatedEnv, runDsh } = await import('../src/dsh.mjs')
const deps = await import('../src/deps.mjs')

const lan = (a, b, c, d) => [a, b, c, d].join('.')
const homeNet = lan(192, 168, 1, 0)
const homeIp = lan(192, 168, 1, 20)
const otherPriv = lan(10, 1, 1, 5)
const ifaces = { eth: [{ family: 'IPv4', cidr: `${homeNet}/24`, internal: false }] }

assert.equal(g.localBindHost?.() || g.LOCAL_HOST, '127.0.0.1')
assert.equal(g.isPrivate(homeIp), true)
assert.equal(g.isPrivate('203.0.113.10'), false)
assert.equal(g.sourceAllowed(homeIp, ifaces), true, 'private address on the local subnet')
assert.equal(g.sourceAllowed(otherPriv, ifaces), false, 'private address on a different subnet')
assert.equal(g.sourceAllowed('203.0.113.10', ifaces), false, 'public address')
assert.equal(g.sourceAllowed('127.0.0.1'), true)
assert.throws(() => g.resolveProjectDir('/tmp/proj', '../proj-evil'), /bad project/)
assert.equal(g.resolveProjectDir('/tmp/proj', 'ok'), path.resolve('/tmp/proj', 'ok'))
const proj = fs.mkdtempSync(path.join(tmp, 'projects'))
const outside = fs.mkdtempSync(path.join(tmp, 'outside'))
fs.symlinkSync(outside, path.join(proj, 'linked'))
assert.throws(() => g.resolveProjectDir(proj, 'linked'), /bad project/)
assert.equal(g.resolveProjectDir(proj, 'fresh'), path.resolve(proj, 'fresh'))
assert.equal(g.requestAllowed({ remoteAddress: '127.0.0.1', host: '127.0.0.1:8765', origin: 'http://evil.example' }).ok, false)
assert.equal(g.requestAllowed({ remoteAddress: '127.0.0.1', host: '127.0.0.1:8765', origin: 'http://127.0.0.1:8765' }).ok, true)
assert.equal(g.requestAllowed({ remoteAddress: '127.0.0.1', host: 'evil.example', origin: '' }).ok, false)
assert.equal(g.requestAllowed({ remoteAddress: '203.0.113.10', host: '127.0.0.1:8765' }).ok, false)
assert.equal(g.peerAllowed({ peers: { allow: ['https://127.0.0.1:8766'] } }, 'https://203.0.113.8:8766'), false)
assert.equal(g.peerAllowed({ peers: { allow: ['https://127.0.0.1:8766'] } }, 'https://127.0.0.1:8766'), true)
assert.equal(g.peerPortEnabled({ apiKey: '', peer: { enabled: true }, peers: { allow: ['https://127.0.0.1:8766'] } }), false)
assert.equal(g.peerPortEnabled({ apiKey: 'test-key', peer: { enabled: false }, peers: { allow: ['https://127.0.0.1:8766'] } }), false)
assert.equal(g.peerPortEnabled({ apiKey: 'test-key', peer: { enabled: true }, peers: { allow: ['https://127.0.0.1:8766'] } }), false)
assert.equal(g.peerPortEnabled({ apiKey: Buffer.alloc(32, 0x22).toString('hex'), peer: { enabled: true }, peers: { allow: ['https://127.0.0.1:8766'] } }), true)
assert.throws(() => peerHeaders({ apiKey: 'test-key' }, { authorization: 'Bearer test-key' }), /pairing key/)
assert(!rd('src/peers.mjs').includes('dgram'), 'no UDP discovery socket')
assert(!rd('src/peers.mjs').includes('apiKey:'), 'peer records do not store the pairing key')
assert(!isAdminTask('fix the server crash') && !isAdminTask('add a security check') && isAdminTask('Run a security audit of the computer'))

const bad = path.join(tmp, 'badcfg'); fs.mkdirSync(bad); fs.writeFileSync(path.join(bad, 'config.json'), '{')
const crashed = spawnSync(process.execPath, ['-e', `process.env.AIME_CONFIG_DIR=${JSON.stringify(bad)}; import('./src/config.mjs').then(m=>m.loadGlobal())`], { cwd: ROOT, encoding: 'utf8' })
assert.notEqual(crashed.status, 0)
assert.match(crashed.stderr, /refusing to start/, crashed.stderr)

const example = JSON.parse(rd('examples/config.json'))
assert.equal(example.listen.host, '127.0.0.1')
assert.equal(example.apiKey, '')
assert.equal(example.peer.enabled, false)
assert(!rd('gui/index.html').includes('innerHTML'))
const yml = rd('flatpak/io.github.venuspcs.AIME.yml')
assert(!/for t in [^;\n]*\bpkexec\b/.test(yml), 'Flatpak does not publish a pkexec host wrapper')
const named = path.join(tmp, 'pkexec'); fs.copyFileSync(path.join(ROOT, 'flatpak/host-tool.sh'), named); fs.chmodSync(named, 0o755)
const blocked = spawnSync(named, ['id'], { encoding: 'utf8' })
assert.equal(blocked.status, 126, blocked.stderr)
const shim = path.join(isolatedEnv({ skills: [] }).PATH.split(':')[0], 'flatpak-spawn')
const spawned = spawnSync(shim, ['--host', 'pkexec', 'id'], { encoding: 'utf8' })
assert.equal(spawned.status, 126)
const hostPs = spawnSync(shim, ['--host', 'ps'], { encoding: 'utf8' })
assert.equal(hostPs.status, 126, 'the agent cannot list host processes')
const hostZram = spawnSync(shim, ['--host', '/usr/bin/cyberdeck-zram'], { encoding: 'utf8' })
assert.equal(hostZram.status, 126, 'the agent cannot open the zram toggle')
assert.throws(() => deps.hostCmd('pkexec', ['id']), /privilege/)
const envOut = path.join(tmp, 'env.txt')
await runDsh({ dsh: { bin: path.join(ROOT, 'test/fake-dsh'), profile: 'headless', permissionMode: 'workspace-write' }, listen: { port: 9 } }, { dir: tmp, name: 'p', skills: [] }, '/dev/null', 'x', () => {}, {}, null, { jobId: 'j', unsandboxed: true })
process.env.AIME_FLATPAK = '1'
process.env.TEST_API_KEY = 'temp'
const out = path.join(tmp, 'env2.txt'); process.env.AIME_ENV_OUT = out
fs.writeFileSync(path.join(tmp, 'dump.sh'), '#!/bin/sh\nenv > "$AIME_ENV_OUT"\necho \'{"type":"final","text":"ok","reason":{"kind":"completed"}}\'\n', { mode: 0o755 })
await runDsh({ dsh: { bin: path.join(tmp, 'dump.sh'), profile: 'h', permissionMode: 'workspace-write' }, listen: { port: 9 } }, { dir: tmp, name: 'p', skills: [] }, '/dev/null', 'x', () => {}, {}, null, { unsandboxed: true })
const dumped = fs.readFileSync(out, 'utf8')
assert.doesNotMatch(dumped, /DBUS_SESSION_BUS_ADDRESS=unix:path=\/run/)
assert.doesNotMatch(dumped, /^TEST_API_KEY=/m)
delete process.env.AIME_FLATPAK

// Live daemon: loopback only, one TLS peer port, CSRF, body cap, pairing without sending the key.
const cfgDir = path.join(tmp, 'live'); fs.mkdirSync(cfgDir)
const peerPort = 18977
const pairing = Buffer.alloc(32, 0x11).toString('hex')
fs.writeFileSync(path.join(cfgDir, 'config.json'), JSON.stringify({
  apiKey: pairing, nodeName: 'alpha', peer: { enabled: true, port: peerPort },
  peers: { allow: ['https://127.0.0.1:' + peerPort] },
  dsh: { bin: 'true' }, catalog: { enabled: false }, plan: { delaySec: 1 }
}))
const child = spawn(process.execPath, ['src/server.mjs'], {
  cwd: ROOT, env: { ...process.env, AIME_CONFIG_DIR: cfgDir, AIME_DATA_DIR: path.join(tmp, 'live-data'), AIME_JOBS_DIR: path.join(tmp, 'jobs'), AIME_PORT: '18976', HOME: path.join(tmp, 'home'), AIME_MAX_BODY: '64' }
})
let log = ''
child.stderr.on('data', d => { log += d })
child.stdout.on('data', d => { log += d })
const port = 18976
const wait = async () => { for (let i = 0; i < 50; i++) { try { await once(port, '/api/status'); return } catch { await new Promise(r => setTimeout(r, 100)) } } throw new Error('server did not start\n' + log) }
function once(p, pathname, { origin, host, method = 'GET', body = null, token = true } = {}) {
  return new Promise((resolve, reject) => {
    const headers = { host: host || `127.0.0.1:${p}`, ...(origin ? { origin } : {}), ...(body ? { 'content-type': 'application/json', 'content-length': Buffer.byteLength(body) } : {}) }
    if (token) {
      const rt = process.env.XDG_RUNTIME_DIR || path.join(os.tmpdir(), `aime-runtime-${process.getuid()}`)
      headers.authorization = 'Bearer ' + fs.readFileSync(path.join(rt, 'aime', 'api-token'), 'utf8').trim()
    }
    const req = http.request({ host: '127.0.0.1', port: p, path: pathname, method, headers }, res => {
      const c = []; res.on('data', d => c.push(d)); res.on('end', () => resolve({ status: res.statusCode, body: Buffer.concat(c).toString(), headers: res.headers }))
    })
    req.on('error', reject); if (body) req.write(body); req.end()
  })
}
try {
  await wait()
  assert.match(log, /127\.0\.0\.1:18976/)
  assert.match(log, new RegExp(`peer port ${peerPort}/tcp`))
  assert.doesNotMatch(log, /0\.0\.0\.0:18976/)
  const bare = await once(port, '/api/status', { token: false })
  assert.equal(bare.status, 401)
  const ok = await once(port, '/api/status')
  assert.equal(ok.status, 200, ok.body)
  assert.equal(ok.headers['access-control-allow-origin'], undefined)
  const evil = await once(port, '/api/jobs', { method: 'POST', origin: 'http://evil.example', body: '{}' })
  assert.equal(evil.status, 403)
  const same = await once(port, '/api/status', { origin: `http://127.0.0.1:${port}` })
  assert.equal(same.status, 200)
  const big = await once(port, '/api/jobs', { method: 'POST', body: '{"x":"' + 'a'.repeat(200) + '"}' })
  assert.equal(big.status, 413)
  const info = await peerFetch({ apiKey: pairing, peers: { allow: ['https://127.0.0.1:' + peerPort] } }, `https://127.0.0.1:${peerPort}/api/peer/info`)
  assert.equal(info.ok, true)
  const heard = await info.json()
  assert.equal(heard.name, 'alpha')
  assert.equal(JSON.stringify(heard).includes(pairing), false)
  await assert.rejects(peerFetch({ apiKey: 'other', peers: { allow: ['https://127.0.0.1:' + peerPort] } }, `https://127.0.0.1:${peerPort}/api/peer/info`))
  await assert.rejects(peerFetch({ apiKey: 'test-key', peers: { allow: ['https://203.0.113.9:8766'] } }, 'https://203.0.113.9:8766/api/peer/info'), /not on this LAN/)
  assert.equal(g.resolveProjectDir('/tmp/proj', '..notes'), path.resolve('/tmp/proj', '..notes'))
} finally { child.kill('SIGTERM') }

const cfg = loadGlobal()
assert.equal(cfg.listen.host, '127.0.0.1')
console.log('PASS lockdown')
