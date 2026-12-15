// The LLM bridge passes exactly one checked request per connection, AIME never
// follows a link the agent left in a folder it can write, and the bwrap sandbox hides all of /run.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import http from 'node:http'
import net from 'node:net'
import os from 'node:os'
import path from 'node:path'
import { spawnSync } from 'node:child_process'

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'aime-g5fx-'))
process.env.AIME_DATA_DIR = path.join(tmp, 'data')
process.env.AIME_CONFIG_DIR = path.join(tmp, 'cfg')
const run = path.join(tmp, 'run'); fs.mkdirSync(run, { mode: 0o700 }); process.env.XDG_RUNTIME_DIR = run
const { startUnixProxy, parseRequestHead } = await import('../src/llmbridge.mjs')
const { realDir, writeFresh, agentsSource, isolatedEnv } = await import('../src/dsh.mjs')
const { sandboxArgv, resolveBwrap } = await import('../src/agentsandbox.mjs')

// ---- 1. The bridge: one request per connection.
const seen = []
const upstream = http.createServer((req, res) => {
  let body = ''
  req.on('data', d => { body += d })
  req.on('end', () => { seen.push({ method: req.method, url: req.url, body, connection: req.headers.connection }); res.end('ok:' + req.url) })
})
await new Promise(r => upstream.listen(0, '127.0.0.1', r))
const sock = path.join(tmp, 'llm.sock')
const proxy = startUnixProxy(sock, upstream.address().port)
await new Promise(r => setTimeout(r, 50))
const raw = (text, wait = 400) => new Promise(resolve => {
  const c = net.connect(sock)
  let out = ''
  c.on('data', d => { out += d })
  c.on('error', () => {})
  c.on('close', () => resolve(out))
  c.write(text)
  setTimeout(() => { c.destroy(); resolve(out) }, wait)
})

const req = (method, p, body = '', extra = '') => `${method} ${p} HTTP/1.1\r\nHost: x\r\n${extra}${body || method === 'POST' ? `Content-Length: ${Buffer.byteLength(body)}\r\n` : ''}\r\n${body}`

// A pipelined second request to the AIME API rides behind an allowed one.
seen.length = 0
let out = await raw(req('POST', '/v1/chat/completions', '{}') + req('GET', '/api/status') + req('POST', '/api/jobs', '{"task":"x"}'))
assert.deepEqual(seen.map(s => s.url), ['/v1/chat/completions'], 'a pipelined request reached the API: ' + JSON.stringify(seen))
assert.match(out, /ok:\/v1\/chat\/completions/)
assert.equal(seen[0].connection, 'close', 'the upstream is told to close after one request')
assert.equal(seen[0].body, '{}')

// Keep-alive: a second request sent after the first answer does not go anywhere.
seen.length = 0
out = await new Promise(resolve => {
  const c = net.connect(sock)
  let got = ''
  c.on('data', d => {
    got += d
    if (got.includes('ok:') && !c.sent) { c.sent = true; c.write(req('GET', '/api/status', '', 'Connection: keep-alive\r\n')) }
  })
  c.on('error', () => {})
  c.on('close', () => resolve(got))
  c.write(req('POST', '/v1/chat/completions', '{}', 'Connection: keep-alive\r\n'))
  setTimeout(() => { c.destroy(); resolve(got) }, 500)
})
assert.deepEqual(seen.map(s => s.url), ['/v1/chat/completions'], 'a keep-alive request reached the API')

// Request smuggling shapes are refused before anything reaches the upstream.
seen.length = 0
for (const bad of [
  'POST /v1/chat/completions HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: chunked\r\n\r\n0\r\n\r\nGET /api/status HTTP/1.1\r\n\r\n',
  'POST /v1/chat/completions HTTP/1.1\r\nHost: x\r\nContent-Length: 2\r\nContent-Length: 40\r\n\r\n{}',
  'POST /v1/chat/completions HTTP/1.1\nHost: x\nContent-Length: 2\n\n{}',
  'POST /v1/chat/completions HTTP/1.1\r\nHost: x\rX: y\r\nContent-Length: 2\r\n\r\n{}',
  'GET /v1/models HTTP/1.1\r\nHost: x\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n\r\n',
  'GET /api/status HTTP/1.1\r\nHost: x\r\n\r\n',
  'POST /v1/chat/completions HTTP/1.1\r\nHost: x\r\nContent-Length: -1\r\n\r\n',
]) {
  out = await raw(bad)
  assert.match(out, /403 Forbidden/, 'refused: ' + JSON.stringify(bad.slice(0, 60)))
}
out = await raw('POST /v1/chat/completions HTTP/1.1\r\nHost: x\r\nX-Pad: ' + 'a'.repeat(20000) + '\r\n\r\n')
assert.match(out, /431/, 'an oversized head is refused')
assert.equal(seen.length, 0, 'a refused request reached the upstream: ' + JSON.stringify(seen))

// A large body split over many writes still arrives whole.
seen.length = 0
const big = JSON.stringify({ messages: [{ role: 'user', content: 'x'.repeat(300000) }] })
out = await new Promise(resolve => {
  const c = net.connect(sock)
  let got = ''
  c.on('data', d => { got += d })
  c.on('close', () => resolve(got))
  const all = Buffer.from(req('POST', '/v1/chat/completions', big))
  let i = 0
  const step = () => { if (i < all.length) { c.write(all.subarray(i, i + 7000)); i += 7000; setImmediate(step) } }
  step()
  setTimeout(() => { c.destroy(); resolve(got) }, 2000)
})
assert.equal(seen.length, 1); assert.equal(seen[0].body.length, big.length, 'the whole body arrived')
assert.equal(parseRequestHead('POST /v1/x HTTP/1.1\r\nContent-Length: 1\r\n\r\n').bodyLength, 1)
proxy.close(); upstream.close()

// ---- 2. Folders the agent can write.
const project = path.join(tmp, 'proj'); fs.mkdirSync(project)
const victim = path.join(tmp, 'victim'); fs.mkdirSync(victim)
fs.symlinkSync(victim, path.join(project, '.aime'))
realDir(path.join(project, '.aime'), { inside: project })
assert.equal(fs.lstatSync(path.join(project, '.aime')).isSymbolicLink(), false, 'a linked .aime is replaced by a real folder')
assert.equal(fs.readdirSync(victim).length, 0)
const secret = path.join(tmp, 'secret.txt'); fs.writeFileSync(secret, 'keep me')
fs.symlinkSync(secret, path.join(project, '.aime', 'agent-env'))
writeFresh(path.join(project, '.aime', 'agent-env'), '{"AIME_LLM_KEY":"k"}')
assert.equal(fs.readFileSync(secret, 'utf8'), 'keep me', 'writing agent-env followed a link')

// The dsh home: a shim swapped for a link to a user file must not overwrite that file.
const data = path.join(tmp, 'data2'), home = path.join(tmp, 'home'); fs.mkdirSync(home)
const bashrc = path.join(home, '.bashrc'); fs.writeFileSync(bashrc, 'user rc')
isolatedEnv({ skills: [] }, { dataDir: data, realHome: home })
fs.rmSync(path.join(data, 'dsh-home', 'bin', 'sudo')); fs.symlinkSync(bashrc, path.join(data, 'dsh-home', 'bin', 'sudo'))
fs.rmSync(path.join(data, 'dsh-home', 'bin'), { recursive: true }); fs.symlinkSync(home, path.join(data, 'dsh-home', 'bin'))
isolatedEnv({ skills: [] }, { dataDir: data, realHome: home })
assert.equal(fs.readFileSync(bashrc, 'utf8'), 'user rc', 'a shim write followed a link into the home folder')
assert.equal(fs.existsSync(path.join(home, 'sudo')), false, 'a linked bin folder was written through')

// ~/.agents is linked only when it is a real folder.
fs.symlinkSync(path.join(home, '.ssh-like'), path.join(home, '.agents'))
fs.mkdirSync(path.join(home, '.ssh-like'))
assert.equal(agentsSource(home), '', 'a linked ~/.agents is not followed')
isolatedEnv({ skills: ['rea'] }, { dataDir: data, realHome: home })
assert.equal(fs.existsSync(path.join(data, 'dsh-home', '.agents')), false)
fs.rmSync(path.join(home, '.agents')); fs.mkdirSync(path.join(home, '.agents'))
assert.equal(agentsSource(home), path.join(home, '.agents'))

// ---- 3. The bwrap sandbox hides /run.
const argv = sandboxArgv('/bin/true', [], { runtimeDir: run, projectDir: project, binds: [path.join(run, 'aime', 'agent-x')] })
const iRun = argv.indexOf('/run')
assert.ok(iRun > 0 && argv[iRun - 1] === '--tmpfs', 'all of /run is a fresh tmpfs')
const iBind = argv.lastIndexOf(path.join(run, 'aime', 'agent-x'))
assert.ok(iBind > iRun && argv.indexOf(run) < iBind, 'the job folder is bound after the runtime folder is hidden')
const bw = resolveBwrap()
if (bw && fs.existsSync('/run')) {
  const hostEntries = fs.readdirSync('/run')
  const agentDir = path.join(run, 'agent-test'); fs.mkdirSync(agentDir, { mode: 0o700 })
  const listing = spawnSync(...(a => [a[0], a.slice(1)])(sandboxArgv('/bin/sh', ['-c', 'ls -A /run; echo END; ls -A ' + JSON.stringify(agentDir)], { runtimeDir: run, binds: [agentDir] })), { encoding: 'utf8' })
  if (listing.status === 0) {
    const inside = listing.stdout.split('END')[0].split('\n').filter(Boolean)
    const leaked = inside.filter(n => hostEntries.includes(n) && !['current-system', 'booted-system', 'opengl-driver', 'wrappers'].includes(n))
    assert.deepEqual(leaked, [], 'host /run entries visible in the sandbox: ' + leaked.join(', '))
  } else console.log('skip live /run check (bwrap cannot start here): ' + listing.stderr.slice(0, 120))
}
console.log('PASS sandbox escape')
