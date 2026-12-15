// A TCP client that resets its connection shows no remote address. That must not count as the Unix socket.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import net from 'node:net'
import http from 'node:http'
import path from 'node:path'
import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { requestAllowed } from '../src/guard.mjs'
import { assertOwnDir } from '../src/apitoken.mjs'

// The gate itself: no address is refused unless the Unix listener vouched for the request.
assert.equal(requestAllowed({ remoteAddress: '', host: '127.0.0.1:8765' }).ok, false)
assert.equal(requestAllowed({ remoteAddress: undefined, host: '127.0.0.1:8765' }).ok, false)
assert.equal(requestAllowed({ unix: true }).ok, true)
assert.equal(requestAllowed({ remoteAddress: '127.0.0.1', host: '127.0.0.1:8765' }).ok, true)

// The runtime folder check: a link or another user's folder is refused.
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'aime-reset-'))
const real = path.join(tmp, 'real'); fs.mkdirSync(real, { mode: 0o700 })
const link = path.join(tmp, 'link'); fs.symlinkSync(real, link)
assert.doesNotThrow(() => assertOwnDir(real))
assert.throws(() => assertOwnDir(link), /not a directory/)
if (process.getuid) assert.throws(() => assertOwnDir(real, process.getuid() + 1), /another user/)
const open = path.join(tmp, 'open'); fs.mkdirSync(open); fs.chmodSync(open, 0o755)
if (process.getuid) assert.throws(() => assertOwnDir(open), /open to other users/)

// End to end: a request sent and then reset must not reach an authenticated route.
const HERE = path.dirname(fileURLToPath(import.meta.url))
const port = 20000 + Math.floor(Math.random() * 20000)
const run = path.join(tmp, 'run'); fs.mkdirSync(run, { mode: 0o700 })
const env = { ...process.env, HOME: tmp, XDG_RUNTIME_DIR: run, AIME_CONFIG_DIR: path.join(tmp, 'cfg'), AIME_DATA_DIR: path.join(tmp, 'data'),
  AIME_PORT: String(port), AIME_PEER_PORT: '0', AIME_OLLAMA_URL: 'http://127.0.0.1:9/v1', AIME_CATALOG_OFFLINE: '1' }
const daemon = spawn(process.execPath, [path.join(HERE, '..', 'src', 'server.mjs')], { env, stdio: 'ignore' })
const stop = () => { try { daemon.kill('SIGKILL') } catch { /* gone */ } }
process.on('exit', stop)

const get = (p, headers = {}) => new Promise((ok, no) => {
  http.get({ host: '127.0.0.1', port, path: p, headers }, r => { let b = ''; r.on('data', d => { b += d }); r.on('end', () => ok({ status: r.statusCode, body: b })) }).on('error', no)
})
const sleep = ms => new Promise(r => setTimeout(r, ms))
let up = false
for (let i = 0; i < 80 && !up; i++) { try { await get('/api/root-requests'); up = true } catch { await sleep(150) } }
assert.ok(up, 'daemon did not start')
const token = fs.readFileSync(path.join(run, 'aime', 'api-token'), 'utf8').trim()
const auth = { authorization: `Bearer ${token}` }

assert.equal((await get('/api/projects')).status, 401, 'no token is refused')
const before = JSON.parse((await get('/api/projects', auth)).body)

// Send a project-creating request with no token, then reset. Repeat, since the reset has to land before the handler reads the address.
const names = []
for (let i = 0; i < 40; i++) {
  const name = `reset-${i}`; names.push(name)
  const payload = JSON.stringify({ name })
  await new Promise(done => {
    const s = net.connect(port, '127.0.0.1', () => {
      s.write(`POST /api/projects HTTP/1.1\r\nHost: 127.0.0.1:${port}\r\nContent-Type: application/json\r\nContent-Length: ${payload.length}\r\n\r\n${payload}`, () => { s.resetAndDestroy(); done() })
    })
    s.on('error', () => done())
  })
}
await sleep(1200)
const after = JSON.parse((await get('/api/projects', auth)).body)
const list = x => JSON.stringify(x)
for (const n of names) assert.ok(!list(after).includes(n), `a reset request created project ${n}`)
assert.equal(list(after), list(before), 'reset requests changed nothing')

stop()
console.log('PASS reset auth')
