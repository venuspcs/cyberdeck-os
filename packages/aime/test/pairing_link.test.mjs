// Two AIME processes pair with a code entered the way the Add peer window does.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import http from 'node:http'
import os from 'node:os'
import path from 'node:path'
import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..')
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'aime-pair-'))
const { peerFetch } = await import('../src/peerlink.mjs')
const { peerPortEnabled, peerHostAllowed } = await import('../src/guard.mjs')
const { pairingAcceptable } = await import('../src/pairing.mjs')

const key = 'ab'.repeat(32)
assert.equal(peerPortEnabled({ apiKey: key, peer: { enabled: true }, peers: { allow: [] } }), true)
assert.equal(peerHostAllowed({ apiKey: key, peers: { allow: [] } }, '127.0.0.1'), false)
assert.equal(peerPortEnabled({ apiKey: '', peer: { enabled: true }, peers: { allow: [] } }), false)

function boot(name, apiPort, peerPort) {
  const base = path.join(tmp, name)
  for (const dir of ['cfg', 'data', 'run', 'home']) fs.mkdirSync(path.join(base, dir), { recursive: true })
  const child = spawn(process.execPath, ['src/server.mjs'], {
    cwd: ROOT,
    env: {
      ...process.env,
      AIME_PORT: String(apiPort),
      AIME_PEER_PORT: String(peerPort),
      AIME_CONFIG_DIR: path.join(base, 'cfg'),
      AIME_DATA_DIR: path.join(base, 'data'),
      XDG_RUNTIME_DIR: path.join(base, 'run'),
      HOME: path.join(base, 'home'),
      AIME_NODE_NAME: name,
    },
  })
  return { child, base, apiPort, peerPort }
}

function call(port, runtime, pathname, body) {
  const token = fs.readFileSync(path.join(runtime, 'aime', 'api-token'), 'utf8').trim()
  const payload = body == null ? null : JSON.stringify(body)
  return new Promise((resolve, reject) => {
    const headers = { authorization: 'Bearer ' + token }
    if (payload) {
      headers['content-type'] = 'application/json'
      headers['content-length'] = Buffer.byteLength(payload)
    }
    const req = http.request({ host: '127.0.0.1', port, path: pathname, method: body == null ? 'GET' : 'POST', headers }, res => {
      const chunks = []
      res.on('data', d => chunks.push(d))
      res.on('end', () => {
        const text = Buffer.concat(chunks).toString()
        let json = {}
        try { json = JSON.parse(text || '{}') } catch { json = { error: text } }
        resolve({ status: res.statusCode, json })
      })
    })
    req.on('error', reject)
    if (payload) req.write(payload)
    req.end()
  })
}

async function ready(node) {
  const file = path.join(node.base, 'run', 'aime', 'api-token')
  for (let i = 0; i < 50; i++) {
    if (fs.existsSync(file)) {
      try {
        const res = await call(node.apiPort, path.join(node.base, 'run'), '/api/status')
        if (res.status === 200) return
      } catch { /* the token file is written before the port is open */ }
    }
    await new Promise(r => setTimeout(r, 100))
  }
  throw new Error('the server did not start')
}

const a = boot('alpha', 19171, 19181)
const b = boot('beta', 19172, 19182)
try {
  await ready(a)
  await ready(b)
  const short = await call(b.apiPort, path.join(b.base, 'run'), '/api/peers/setup', { apiKey: '1234', enabled: true })
  assert.equal(short.status, 400)
  assert.match(short.json.error || '', /not valid/)
  assert.equal((short.json.error || '').includes('AIME generates the pairing secret'), false)

  const made = await call(a.apiPort, path.join(a.base, 'run'), '/api/peers/setup', { generate: true, enabled: true })
  assert.equal(made.status, 200)
  const secret = fs.readFileSync(path.join(a.base, 'run', 'aime', 'pairing-secret'), 'utf8').trim()
  assert.equal(pairingAcceptable(secret), true)
  assert.equal(made.json.portOpen, true)
  assert.match(made.json.warning || '', /Add the other machine/)

  const typed = await call(b.apiPort, path.join(b.base, 'run'), '/api/peers/setup', {
    apiKey: secret,
    enabled: true,
    add: { url: '127.0.0.1:' + a.peerPort, name: 'alpha' },
  })
  assert.equal(typed.status, 200, typed.json.error || '')
  assert.equal(typed.json.hasKey, true)
  assert.equal(fs.readFileSync(path.join(b.base, 'run', 'aime', 'pairing-secret'), 'utf8').trim(), secret)

  const back = await call(a.apiPort, path.join(a.base, 'run'), '/api/peers/setup', {
    add: { url: '127.0.0.1:' + b.peerPort, name: 'beta' },
  })
  assert.equal(back.status, 200, back.json.error || '')

  const info = await peerFetch(
    { apiKey: secret, peers: { allow: ['https://127.0.0.1:' + b.peerPort] } },
    'https://127.0.0.1:' + b.peerPort + '/api/peer/info',
  )
  assert.equal(info.ok, true)
  assert.equal((await info.json()).name, 'beta')
  console.log('PASS pairing link')
} finally {
  a.child.kill('SIGTERM')
  b.child.kill('SIGTERM')
}
