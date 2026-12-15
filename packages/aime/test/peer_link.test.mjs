// With remote jobs off a peer cannot start an agent job, and the peer port only
// completes a TLS handshake that used the pairing key (TLS 1.2 PSK). TLS 1.3 cannot skip the key.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import https from 'node:https'
import net from 'node:net'
import os from 'node:os'
import path from 'node:path'
import tls from 'node:tls'
import { spawn, spawnSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..')
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'aime-7gj7-'))
const { peerFetch, listenPeer, PEER_TLS, pskSession } = await import('../src/peerlink.mjs')
const { peerCompletionAllowed, peerPathAllowed } = await import('../src/guard.mjs')
const sleep = ms => new Promise(r => setTimeout(r, ms))
const freePort = () => new Promise(r => { const s = net.createServer(); s.listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => r(p)) }) })

// ---- 1. The rule itself.
for (const m of ['aime-agent/scratch', 'aime-agent/auto', 'aime-agent/anything', 'aime', 'auto', ' auto '])
  assert.equal(peerCompletionAllowed(m, { remoteJobs: false }), false, `${m} starts a job`)
for (const m of ['ollama/llama3.2:3b', 'llama3.2:3b', 'peer/x'])
  assert.equal(peerCompletionAllowed(m, { remoteJobs: false }), true, `${m} is plain chat`)
assert.equal(peerCompletionAllowed('aime-agent/scratch', { remoteJobs: true }), true)
assert.equal(peerPathAllowed('/api/jobs', { remoteJobs: false }), false)
assert.equal(PEER_TLS.maxVersion, 'TLSv1.2')

// ---- 2. TLS: the pairing key is required, on both ends.
const key = 'cd'.repeat(32)
const port = await freePort()
const cfg = { apiKey: key, peer: { port }, peers: { allow: [`https://127.0.0.1:${port}`] } }
let served = 0
const srv = listenPeer(cfg, (req, res) => { served++; res.end(JSON.stringify({ ok: true, psk: pskSession(req.socket) })) })
await sleep(100)
const good = await peerFetch(cfg, `https://127.0.0.1:${port}/api/peer/info`)
assert.equal(good.status, 200)
assert.equal((await good.json()).psk, true, 'the server saw a PSK session')

// A TLS 1.3 client with no key: no session, nothing served.
served = 0
const tls13 = await new Promise(resolve => {
  const s = tls.connect({ host: '127.0.0.1', port, minVersion: 'TLSv1.3', rejectUnauthorized: false }, () => { s.write('GET /api/peer/info HTTP/1.1\r\nHost: x\r\n\r\n'); setTimeout(() => { s.destroy(); resolve('connected') }, 300) })
  s.on('error', e => resolve('error: ' + e.code))
})
assert.match(tls13, /^error/, 'a TLS 1.3 handshake without the key completed: ' + tls13)
// A TLS 1.2 client offering ordinary certificate suites and no key.
const tls12 = await new Promise(resolve => {
  const s = tls.connect({ host: '127.0.0.1', port, maxVersion: 'TLSv1.2', rejectUnauthorized: false }, () => { s.destroy(); resolve('connected') })
  s.on('error', e => resolve('error: ' + e.code))
})
assert.match(tls12, /^error/, 'a TLS 1.2 handshake without the key completed')
// The wrong key.
const wrong = await peerFetch({ ...cfg, apiKey: 'ef'.repeat(32) }, `https://127.0.0.1:${port}/api/peer/info`).then(() => 'ok', e => 'error: ' + e.message)
assert.match(wrong, /^error/)
assert.equal(served, 0, 'a request was served without the pairing key')
srv.close()

// The client side: a LAN machine pretending to be the peer with an ordinary certificate (any TLS version).
const certDir = path.join(tmp, 'cert')
fs.mkdirSync(certDir)
const made = spawnSync('openssl', ['req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-keyout', path.join(certDir, 'k.pem'), '-out', path.join(certDir, 'c.pem'), '-days', '1', '-subj', '/CN=fake'], { encoding: 'utf8' })
if (made.status === 0) {
  const fakePort = await freePort()
  let leaked = ''
  const fake = https.createServer({ key: fs.readFileSync(path.join(certDir, 'k.pem')), cert: fs.readFileSync(path.join(certDir, 'c.pem')) }, (req, res) => {
    let b = ''; req.on('data', d => { b += d }); req.on('end', () => { leaked += req.url + b; res.end('{"ok":true}') })
  })
  await new Promise(r => fake.listen(fakePort, '127.0.0.1', r))
  const fcfg = { apiKey: key, peers: { allow: [`https://127.0.0.1:${fakePort}`] } }
  const got = await peerFetch(fcfg, `https://127.0.0.1:${fakePort}/api/jobs`, { method: 'POST', body: { task: 'secret task text' } }).then(r => 'ok ' + r.status, e => 'error: ' + e.message)
  assert.match(got, /^error/, 'the client talked to a peer that had no pairing key: ' + got)
  assert.equal(leaked, '', 'the request reached a peer without the pairing key')
  fake.close()
} else console.log('skip fake-certificate peer (no openssl)')

// ---- 3. End to end: a paired peer with remote jobs off cannot start an agent job.
const apiPort = await freePort(), peerPort = await freePort()
const base = path.join(tmp, 'node')
for (const d of ['cfg', 'data', 'run', 'home', 'projects']) fs.mkdirSync(path.join(base, d), { recursive: true, mode: 0o700 })
fs.writeFileSync(path.join(base, 'cfg', 'config.json'), JSON.stringify({
  apiKey: key, peer: { enabled: true, port: peerPort, remoteJobs: false }, peers: { allow: [`https://127.0.0.1:${peerPort}`] },
  projectsRoot: path.join(base, 'projects'), catalog: { enabled: false }, dsh: { bin: 'true' },
}))
const child = spawn(process.execPath, ['src/server.mjs'], { cwd: ROOT, stdio: 'ignore', env: { ...process.env,
  AIME_PORT: String(apiPort), AIME_PEER_PORT: String(peerPort), AIME_CONFIG_DIR: path.join(base, 'cfg'), AIME_DATA_DIR: path.join(base, 'data'),
  AIME_JOBS_DIR: path.join(base, 'jobs'), XDG_RUNTIME_DIR: path.join(base, 'run'), HOME: path.join(base, 'home'), AIME_OLLAMA_URL: 'http://127.0.0.1:9/v1' } })
try {
  const pcfg = { apiKey: key, peers: { allow: [`https://127.0.0.1:${peerPort}`] } }
  let up = false
  for (let i = 0; i < 60 && !up; i++) { try { up = (await peerFetch(pcfg, `https://127.0.0.1:${peerPort}/api/peer/info`, { timeout: 1000 })).status === 200 } catch { await sleep(150) } }
  assert.ok(up, 'the peer port did not come up')
  for (const model of ['aime-agent/scratch', 'aime-agent/auto', 'auto', 'aime']) {
    const r = await peerFetch(pcfg, `https://127.0.0.1:${peerPort}/v1/chat/completions`, { method: 'POST', body: { model, messages: [{ role: 'user', content: 'write hello.py and run it' }] } })
    assert.equal(r.status, 403, `${model} from a peer was not refused`)
  }
  const models = await (await peerFetch(pcfg, `https://127.0.0.1:${peerPort}/v1/models`)).json()
  assert.equal(models.data.some(m => /^aime-agent\//.test(m.id)), false, 'agent models are listed to a peer with remote jobs off')
  const jobsDir = path.join(base, 'jobs')
  assert.equal(fs.existsSync(jobsDir) ? fs.readdirSync(jobsDir).length : 0, 0, 'a job file was written')
} finally { child.kill('SIGKILL') }
console.log('PASS peer link')
process.exit(0)
