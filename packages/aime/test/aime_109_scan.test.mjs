// A LAN scan lists machines. It is not a handshake.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..')
const { discoveryOwnAddresses, scanResponse } = await import('../src/peerscan.mjs')
const { Peers } = await import('../src/peers.mjs')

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

console.log('PASS aime scan is not a handshake')
