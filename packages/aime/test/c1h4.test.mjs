import assert from 'node:assert/strict'
import fs from 'node:fs'
import net from 'node:net'
import os from 'node:os'
import path from 'node:path'
import { spawn } from 'node:child_process'

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'aime-c1-'))
process.env.AIME_DATA_DIR = path.join(tmp, 'data')
process.env.AIME_CONFIG_DIR = path.join(tmp, 'cfg')
process.env.XDG_RUNTIME_DIR = path.join(tmp, 'run')
fs.mkdirSync(process.env.XDG_RUNTIME_DIR, { recursive: true })
process.env.AIME_SANDBOX = '0'
process.env.AIME_BWRAP = 'refuse'

const { runDsh } = await import('../src/dsh.mjs')
const { sandboxArgv, portalSandboxArgv, probeArgs, probeClosed, SANDBOX_REFUSAL } = await import('../src/agentsandbox.mjs')
const { startUnixProxy, llmRequestAllowed } = await import('../src/llmbridge.mjs')
const { seal, openVault, vaultKeyPath } = await import('../src/x/vault.mjs')

const marker = path.join(tmp, 'ran')
const bin = path.join(tmp, 'run.sh')
fs.writeFileSync(bin, `#!/bin/sh\ntouch ${JSON.stringify(marker).slice(1, -1)}\n`, { mode: 0o755 })
const refused = await runDsh(
  { dsh: { bin, profile: 'h', permissionMode: 'workspace-write' }, listen: { port: 9 } },
  { dir: tmp, name: 'p', skills: [] }, '/dev/null', 'x', () => {},
)
assert.equal(refused.code, 127)
assert.equal(refused.final, SANDBOX_REFUSAL)
assert.equal(fs.existsSync(marker), false)
assert.equal(process.env.AIME_SANDBOX, '0')

delete process.env.AIME_BWRAP
const runtime = path.join(tmp, 'runtime')
fs.mkdirSync(runtime)
const bus = path.join(runtime, 'bus')
const busServer = net.createServer()
await new Promise(resolve => busServer.listen(bus, resolve))
const sand = sandboxArgv('/bin/sh', ['-c', `DBUS_SESSION_BUS_ADDRESS=unix:path:${bus} /usr/bin/flatpak-spawn --host id; echo EXIT:$?`], { runtimeDir: runtime })
const escaped = await new Promise(resolve => {
  const child = spawn(sand[0], sand.slice(1))
  let out = ''
  child.stdout.on('data', d => { out += d })
  child.stderr.on('data', d => { out += d })
  child.on('close', code => resolve({ code, out }))
})
busServer.close()
assert.doesNotMatch(escaped.out, /uid=/)
assert.doesNotMatch(escaped.out, /EXIT:0/)
const portal = portalSandboxArgv(process.execPath, ['dsh'], { projectDir: '/work', socketPath: '/work/.aime/llm.sock' })
assert.equal(portal.includes('--host'), false)
assert.equal(portal.some(part => part.includes('allow-dbus') || part.includes('share-network')), false)
assert.equal(portal.includes('--sandbox'), true)
assert.equal(portal.includes('--no-network'), true)
assert.equal(portal.includes('--sandbox-expose-path=/work'), true)
assert.equal(portal.includes('--sandbox-expose-path=/work/.aime/llm.sock'), true)
const [probeCmd, ...probeArgv] = probeArgs()
const checked = sandboxArgv(probeCmd, probeArgv, { runtimeDir: runtime })
const probeOut = await new Promise(resolve => {
  const child = spawn(checked[0], checked.slice(1))
  let out = ''
  child.stdout.on('data', d => { out += d })
  child.stderr.on('data', d => { out += d })
  child.on('close', () => resolve(out))
})
assert.equal(probeClosed(probeOut), true, probeOut)

assert.equal(llmRequestAllowed('GET /api/status HTTP/1.1'), false)
assert.equal(llmRequestAllowed('POST /llm/p/ollama/v1/chat/completions HTTP/1.1'), true)
for (const blocked of [
  '/v1/../api/peers/setup',
  '/llm/../api/peers/setup',
  '/v1/%2e%2e/api/root-requests',
  '/v1/%2E%2E%2Fapi/peer/info',
  '//api/peers/setup',
  '/v1/%252e%252e/api/peers/setup',
  '/llm/%252e%252e/api/peers/setup',
  '/v1/%25252e/api/peers/setup',
]) assert.equal(llmRequestAllowed(`GET ${blocked} HTTP/1.1`), false, blocked)
const seen = []
const api = net.createServer(socket => {
  let buf = ''
  socket.on('data', d => {
    buf += d
    if (!buf.includes('\r\n')) return
    seen.push(buf.split('\r\n', 1)[0])
    socket.end('HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok')
  })
})
await new Promise(resolve => api.listen(0, '127.0.0.1', resolve))
const sock = path.join(tmp, 'llm.sock')
const proxy = startUnixProxy(sock, api.address().port)
await new Promise(resolve => proxy.on('listening', resolve))
async function ask(request) {
  return new Promise(resolve => {
    const c = net.connect(sock)
    let raw = ''
    const timer = setTimeout(() => { c.destroy(); resolve(raw) }, 1000)
    c.on('connect', () => c.write(request))
    c.on('data', d => { raw += d })
    c.on('end', () => { clearTimeout(timer); resolve(raw) })
  })
}
assert.match(await ask('GET /api/peers/setup HTTP/1.1\r\nHost: localhost\r\n\r\n'), /403/)
const blocked = [
  ['GET', '/v1/../api/peers/setup'],
  ['GET', '/llm/../api/peers/setup'],
  ['GET', '/v1/%2e%2e/api/root-requests'],
  ['GET', '/v1/%2E%2E%2Fapi/peer/info'],
  ['GET', '//api/peers/setup'],
  ['GET', '/v1/%252e%252e/api/peers/setup'],
  ['GET', '/llm/%252e%252e/api/peers/setup'],
  ['POST', '/v1/%252e%252e/api/root-requests'],
  ['GET', '/v1/%25252e/api/peers/setup'],
]
for (const [method, path] of blocked) {
  assert.match(await ask(`${method} ${path} HTTP/1.1\r\nHost: localhost\r\nContent-Length: 0\r\n\r\n`), /403/, path)
}
assert.deepEqual(seen, [])
assert.match(await ask('GET /v1/models HTTP/1.1\r\nHost: localhost\r\n\r\n'), /200/)
assert.match(await ask('POST /v1/chat/completions HTTP/1.1\r\nHost: localhost\r\nContent-Length: 2\r\n\r\n{}'), /200/)
assert.deepEqual(seen, ['GET /v1/models HTTP/1.1', 'POST /v1/chat/completions HTTP/1.1'])
proxy.close(); api.close()

const vaultDir = path.join(tmp, 'vault')
fs.mkdirSync(vaultDir)
seal(vaultDir, { app: { clientId: 'c', clientSecret: 's' }, accounts: [] })
assert.equal(fs.existsSync(path.join(vaultDir, 'x-vault.key')), false)
assert.equal(fs.statSync(vaultKeyPath()).mode & 0o777, 0o600)
assert.equal(openVault(vaultDir).app.clientSecret, 's')
const hidden = sandboxArgv('/bin/sh', ['-c', `cat ${vaultKeyPath()} 2>/dev/null || true`], { runtimeDir: process.env.XDG_RUNTIME_DIR })
const read = await new Promise(resolve => {
  const child = spawn(hidden[0], hidden.slice(1))
  let out = ''
  child.stdout.on('data', d => { out += d })
  child.on('close', () => resolve(out))
})
assert.equal(read, '')

console.log('PASS c1 h4')
