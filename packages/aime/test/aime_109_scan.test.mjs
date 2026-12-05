// A LAN scan lists machines. It is not a handshake.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..')
const { discoveryOwnAddresses, scanResponse } = await import('../src/peerscan.mjs')
const { Peers, judgeProbe } = await import('../src/peers.mjs')

const dot = (...parts) => parts.join('.')
const mine = dot(192, 168, 4, 20)
const other = dot(192, 168, 4, 21)
const own = discoveryOwnAddresses({
  eth0: [{ family: 'IPv4', address: mine, internal: false }],
  lo: [{ family: 'IPv4', address: '127.0.0.1', internal: true }],
})
assert.equal(own.has(mine), true)
assert.equal(own.has('127.0.0.1'), true)
assert.equal(own.has(other), false)

const book = {
  savedPeers: [{ url: 'https://' + other + ':8766', name: 'Desk' }],
  lockouts: [],
  moves: [{ name: 'Desk', to: 'https://' + other + ':8766', prompt: 'Desk moved' }],
  sameName: { name: 'Rig', warning: 'Both machines are named Rig. Rename one in Settings.' },
}
const found = [
  { name: 'Rig', url: 'https://' + mine + ':8766', address: mine },
  { name: 'Desk', url: 'https://' + other + ':8766', address: other },
]
const scanned = scanResponse(found, book, own)
assert.equal(scanned.found.length, 1)
assert.equal(scanned.found[0].address, other)
assert.deepEqual(scanned.moves, [])
assert.equal(scanned.sameName, null)
assert.equal(scanned.savedPeers.length, 1)

const peers = new Peers({ nodeName: 'Rig', peers: { names: {} } })
assert.equal(peers.sameName, null)
assert.equal(peers.list().some(p => p.name === 'Rig'), false)
const server = fs.readFileSync(path.join(ROOT, 'src', 'server.mjs'), 'utf8')
const scan = server.slice(server.indexOf("p === '/api/peers/scan'"))
assert.equal(scan.includes('noteIdentity'), false)
assert.match(scan, /scanResponse\(/)

const saved = 'https://' + other + ':8766'
const peerCfg = { nodeName: 'Rig', apiKey: 'ab'.repeat(32), peers: { allow: [saved], names: { [saved]: 'Desk' } } }
const live = new Peers(peerCfg)
const seenAt = 5_000_000
live.map.set(saved, { name: 'Desk', url: saved, seen: seenAt, verified: true })
const missed = judgeProbe({ nodeName: 'Rig', names: peerCfg.peers.names, url: saved, errorKind: 'unreachable' })
live.recordProbe(saved, missed, null)
assert.equal(live.map.has(saved), true)
assert.equal(live.list(seenAt + 29000).length, 1)
assert.equal(live.list(seenAt + 30000).length, 0)
assert.equal(live.map.has(saved), false)
live.map.set(saved, { name: 'Desk', url: saved, seen: seenAt, verified: true })
const wrong = judgeProbe({ nodeName: 'Rig', names: peerCfg.peers.names, url: saved, errorKind: 'mismatch' })
live.recordProbe(saved, wrong, null)
assert.equal(live.map.has(saved), false)
live.map.set(saved, { name: 'Rig', url: saved, seen: seenAt, verified: true })
const named = judgeProbe({ nodeName: 'Rig', names: peerCfg.peers.names, url: saved, info: { name: 'Rig' } })
live.recordProbe(saved, named, { name: 'Rig' })
assert.equal(live.map.has(saved), false)

console.log('PASS aime scan is not a handshake')
