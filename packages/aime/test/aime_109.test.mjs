// AIME 1.0.9 peer fixes. Messages and lockouts never include a pairing code.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import http from 'node:http'
import os from 'node:os'
import path from 'node:path'
import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..')
const cfgDir = fs.mkdtempSync(path.join(os.tmpdir(), 'aime-109-cfg-'))
const savedConfig = process.env.AIME_CONFIG_DIR
const savedName = process.env.AIME_NODE_NAME
process.env.AIME_CONFIG_DIR = cfgDir
delete process.env.AIME_NODE_NAME

const { loadGlobal } = await import('../src/config.mjs')
const {
  handshakeAllowed, noteHandshakeFailure, noteHandshakeSuccess, clearHandshakeFailures, lockedOutPeers,
  peerFailureKind, peerResultMessage, PSK_CIPHERS, canonIp,
} = await import('../src/peerlink.mjs')
const { peerTargetError, sourceAllowed, ownLanAddresses } = await import('../src/guard.mjs')
const { Peers, judgeProbe, statusForSaved, sameNameWarning, movePrompt } = await import('../src/peers.mjs')

const hidden = 'ab'.repeat(32)
const cfgFile = path.join(cfgDir, 'config.json')

fs.writeFileSync(cfgFile, JSON.stringify({ nodeName: '' }))
assert.equal(loadGlobal().nodeName, os.hostname())
fs.writeFileSync(cfgFile, JSON.stringify({ nodeName: '   ' }))
assert.equal(loadGlobal().nodeName, os.hostname())
fs.rmSync(cfgFile)
assert.equal(loadGlobal().nodeName, os.hostname())
fs.writeFileSync(cfgFile, JSON.stringify({ nodeName: 'Rig' }))
assert.equal(loadGlobal().nodeName, 'Rig')
process.env.AIME_NODE_NAME = 'Deck'
assert.equal(loadGlobal().nodeName, 'Deck')
delete process.env.AIME_NODE_NAME

const fails = new Map()
const dot = (...parts) => parts.join('.')
const ip = dot(10, 1, 2, 3)
const t0 = 1_000_000
noteHandshakeFailure('::ffff:' + ip, fails, t0)
assert.deepEqual(fails.get(ip), { count: 1, firstAt: t0 })
assert.equal(canonIp('::ffff:' + ip), ip)
for (let i = 0; i < 6; i++) noteHandshakeFailure(ip, fails, t0 + i)
assert.equal(handshakeAllowed(ip, fails, t0), true)
noteHandshakeFailure(ip, fails, t0)
assert.equal(fails.get(ip).count, 8)
assert.equal(handshakeAllowed(ip, fails, t0), false)
const locked = lockedOutPeers(fails, t0 + 60_000)
assert.equal(locked.length, 1)
assert.equal(locked[0].ip, ip)
assert.equal(locked[0].minutes, 9)
assert.equal(locked[0].message, `Too many failed tries from ${ip}. Try again in 9 minutes.`)
assert.equal(JSON.stringify(locked).includes(hidden), false)
assert.equal(handshakeAllowed(ip, fails, t0 + 10 * 60 * 1000), true)
assert.equal(lockedOutPeers(fails, t0 + 10 * 60 * 1000).length, 0)
noteHandshakeFailure(ip, fails, t0)
const other = dot(10, 9, 9, 9)
noteHandshakeFailure(other, fails, t0)
noteHandshakeSuccess(ip, fails)
assert.equal(handshakeAllowed(ip, fails, t0), true)
assert.equal(fails.has(other), true)
clearHandshakeFailures(fails)
assert.equal(fails.size, 0)

assert.equal(peerFailureKind(Object.assign(new Error('peer timeout ' + hidden), { code: 'ETIMEDOUT' })), 'unreachable')
assert.equal(peerFailureKind(Object.assign(new Error('connect ECONNREFUSED ' + hidden), { code: 'ECONNREFUSED' })), 'unreachable')
assert.equal(peerFailureKind(Object.assign(new Error('handshake failure ' + hidden), { code: 'ERR_SSL_SSLV3_ALERT_HANDSHAKE_FAILURE' })), 'mismatch')
assert.equal(peerFailureKind(Object.assign(new Error('socket hang up'), { code: 'ECONNRESET' })), 'unreachable')
assert.equal(peerFailureKind(new Error('socket hang up')), 'unreachable')
assert.equal(peerResultMessage({ ok: false, reason: peerFailureKind(Object.assign(new Error('socket hang up'), { code: 'ECONNRESET' })) }), 'Nothing answered at that address (is AIME open there, and is port 8766 allowed?)')
assert.equal(peerResultMessage({ ok: true, name: 'Desk' }), 'Connected to Desk')
assert.equal(peerResultMessage({ ok: false, reason: 'unreachable' }), 'Nothing answered at that address (is AIME open there, and is port 8766 allowed?)')
assert.equal(peerResultMessage({ ok: false, reason: 'mismatch' }), "AIME answered but the pairing code doesn't match")
for (const text of [
  peerResultMessage({ ok: false, reason: peerFailureKind(Object.assign(new Error(hidden), { code: 'ERR_SSL_SSLV3_ALERT_HANDSHAKE_FAILURE' })) }),
  peerResultMessage({ ok: false, reason: 'unreachable' }),
]) assert.equal(text.includes(hidden), false)

assert.equal(peerTargetError('127.0.0.1:8766'), 'That address is this computer (loopback).')
assert.equal(peerTargetError('localhost'), 'That address is this computer (loopback).')
assert.equal(peerTargetError('8.8.8.8'), 'That address is not on a local network.')
const lan = dot(10, 1, 1, 9)
const mine = dot(192, 168, 1, 20)
assert.equal(peerTargetError(lan + ':70000'), 'That port is not valid.')
assert.equal(peerTargetError(mine, [mine]), 'That address is this computer.')
assert.equal(peerTargetError(lan, [mine]), '')
assert.equal(peerTargetError('127.0.0.1', [], { allowLoopback: true }), '')
assert.equal(sourceAllowed('8.8.8.8'), false)
assert.equal(sourceAllowed('203.0.113.9'), false)
assert.equal(PSK_CIPHERS, 'ECDHE-PSK-CHACHA20-POLY1305:ECDHE-PSK-AES256-CBC-SHA384')

const oldIp = dot(192, 168, 1, 190)
const newIp = dot(192, 168, 1, 175)
const saved = 'https://' + oldIp + ':8766'
const movedUrl = 'https://' + newIp + ':8766'
const names = { [saved]: 'Desk' }
const moved = judgeProbe({ nodeName: 'Rig', names, url: movedUrl, info: { name: 'Desk' } })
assert.equal(moved.keep, true)
assert.equal(moved.prompt || moved.move.prompt, 'Desk moved to ' + newIp + '. Update?')
assert.equal(movePrompt('Desk', newIp), moved.move.prompt)
const same = judgeProbe({ nodeName: 'Rig', names, url: movedUrl, info: { name: 'Rig' } })
assert.equal(same.keep, false)
assert.equal(same.sameName.warning, sameNameWarning('Rig'))
assert.equal(same.sameName.warning, 'Both machines are named Rig. Rename one in Settings.')
const home = judgeProbe({ nodeName: 'Rig', names, url: saved, info: { name: 'Desk' } })
assert.equal(home.keep, true)
assert.equal(home.move, null)
assert.equal(home.label, 'Connected')
assert.equal(judgeProbe({ nodeName: 'Rig', names, url: saved, errorKind: 'mismatch' }).label, 'Code mismatch')
assert.equal(judgeProbe({ nodeName: 'Rig', names, url: saved, errorKind: 'unreachable' }).label, 'Not answering')

const allow = [saved]
const peerCfg = { nodeName: 'Rig', apiKey: hidden, peers: { allow, names: { ...names } } }
const peers = new Peers(peerCfg)
peers.noteIdentity('Desk', movedUrl)
assert.equal(peers.moveList()[0].prompt, 'Desk moved to ' + newIp + '. Update?')
assert.deepEqual(peerCfg.peers.allow, allow)
assert.equal(peers.list().length, 0)
peers.noteIdentity('Rig', movedUrl)
assert.equal(peers.sameName.warning, 'Both machines are named Rig. Rename one in Settings.')
assert.equal(peers.list().some(p => p.name === 'Rig'), false)
assert.equal(statusForSaved(saved, { status: 'connected' }, []).label, 'Connected')
assert.equal(statusForSaved(saved, { status: 'mismatch' }, []).label, 'Code mismatch')
assert.equal(statusForSaved(saved, null, []).label, 'Not answering')
assert.equal(statusForSaved(saved, { status: 'connected' }, [{ ip: oldIp, minutes: 4 }]).label, 'Locked out')

const pkg = JSON.parse(fs.readFileSync(path.join(ROOT, 'package.json'), 'utf8'))
const serverSrc = fs.readFileSync(path.join(ROOT, 'src', 'server.mjs'), 'utf8')
const linkSrc = fs.readFileSync(path.join(ROOT, 'src', 'peerlink.mjs'), 'utf8')
const changelog = fs.readFileSync(path.join(ROOT, 'CHANGELOG.md'), 'utf8')
const yml = fs.readFileSync(path.join(ROOT, 'flatpak', 'io.github.venuspcs.AIME.yml'), 'utf8')
const gui = fs.readFileSync(path.join(ROOT, 'desktop', 'aime_gui.py'), 'utf8')
assert.equal(pkg.version, '3.0.0')
assert.match(serverSrc, /version: '2\.8\.[12345678]'/)
assert.match(serverSrc, /clearHandshakeFailures\(\)/)
assert.match(serverSrc, /lockedOutPeers\(\)/)
assert.match(linkSrc, /sourceAllowed\(sock\.remoteAddress\)/)
assert.match(changelog, /## 1\.0\.10/)
assert.match(yml, /AIME Flatpak 2\.8\.[12345678]/)
assert.match(gui, /Version 2\.8\.[12345678]/)
assert.equal(serverSrc.includes(hidden), false)
assert.equal(gui.includes(hidden), false)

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
        try { json = JSON.parse(text || '{}') } catch { json = {} }
        resolve({ status: res.statusCode, json, text })
      })
    })
    req.on('error', reject)
    if (payload) req.write(payload)
    req.end()
  })
}

const live = fs.mkdtempSync(path.join(os.tmpdir(), 'aime-109-live-'))
const runtime = path.join(live, 'run')
for (const dir of ['cfg', 'data', 'run', 'home']) fs.mkdirSync(path.join(live, dir), { recursive: true })
const child = spawn(process.execPath, ['src/server.mjs'], {
  cwd: ROOT,
  env: {
    ...process.env,
    AIME_PORT: '19371',
    AIME_PEER_PORT: '19381',
    AIME_CONFIG_DIR: path.join(live, 'cfg'),
    AIME_DATA_DIR: path.join(live, 'data'),
    XDG_RUNTIME_DIR: runtime,
    HOME: path.join(live, 'home'),
    AIME_NODE_NAME: 'rig',
  },
})
try {
  for (let i = 0; i < 50; i++) {
    if (fs.existsSync(path.join(runtime, 'aime', 'api-token'))) {
      try {
        const ping = await call(19371, runtime, '/api/status')
        if (ping.status === 200) break
      } catch { /* token file is written before the port opens */ }
    }
    if (i === 49) throw new Error('the server did not start')
    await new Promise(r => setTimeout(r, 100))
  }
  const junk = '1234abcd'
  const loop = await call(19371, runtime, '/api/peers/test', { url: '127.0.0.1:8766', apiKey: junk })
  assert.equal(loop.status, 400)
  assert.match(loop.json.error || '', /loopback/)
  assert.equal(loop.text.includes(junk), false)
  const pub = await call(19371, runtime, '/api/peers/test', { url: '8.8.8.8', apiKey: junk })
  assert.equal(pub.status, 400)
  assert.match(pub.json.error || '', /not on a local network/)
  assert.equal(pub.text.includes(junk), false)
  const badPort = await call(19371, runtime, '/api/peers/test', { url: dot(10, 1, 1, 9) + ':70000', apiKey: junk })
  assert.equal(badPort.status, 400)
  assert.match(badPort.json.error || '', /port is not valid/)
  assert.equal(badPort.text.includes(junk), false)
  const made = await call(19371, runtime, '/api/peers/setup', { generate: true, enabled: false })
  assert.equal(made.status, 200)
  const secret = fs.readFileSync(path.join(runtime, 'aime', 'pairing-secret'), 'utf8').trim()
  assert.equal(made.text.includes(secret), false)
  assert.ok(Array.isArray(made.json.lockouts))
  const own = ownLanAddresses()
  if (own.length) {
    const selfAdd = await call(19371, runtime, '/api/peers/setup', { add: { url: own[0], name: 'self' } })
    assert.equal(selfAdd.status, 400)
    assert.match(selfAdd.json.error || '', /this computer/)
    assert.equal(selfAdd.text.includes(secret), false)
  }
  const again = await call(19371, runtime, '/api/peers/setup', { apiKey: secret })
  assert.equal(again.status, 200)
  assert.equal(again.text.includes(secret), false)
  assert.ok(Array.isArray(again.json.lockouts))
  const localPeer = await call(19371, runtime, '/api/peers/setup', { add: { url: '127.0.0.1:9', name: 'loop' } })
  assert.equal(localPeer.status, 200, localPeer.json.error || '')
  assert.equal(localPeer.text.includes(secret), false)
  const row = (localPeer.json.savedPeers || []).find(p => String(p.url || '').includes('127.0.0.1'))
  assert.equal(row.name, 'loop')
  assert.equal(['Connected', 'Not answering', 'Code mismatch', 'Locked out'].includes(row.status), true)
  console.log('PASS aime 1.0.9')
} finally {
  child.kill('SIGTERM')
  if (savedConfig == null) delete process.env.AIME_CONFIG_DIR
  else process.env.AIME_CONFIG_DIR = savedConfig
  if (savedName == null) delete process.env.AIME_NODE_NAME
  else process.env.AIME_NODE_NAME = savedName
}
