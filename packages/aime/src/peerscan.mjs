// Explicit LAN discovery. A scan lists machines; it never adds them.
// The pairing key is not in any packet. Only a short fingerprint is.
import dgram from 'node:dgram'
import os from 'node:os'
import { createHash, randomBytes } from 'node:crypto'
import { ipv4, isLoopback, isPrivate, PEER_PORT } from './guard.mjs'

export const DISCOVERY_PORT = 8767

export function keyFingerprint(key) {
  if (!key) return ''
  return createHash('sha256').update(String(key)).digest('hex').slice(0, 8)
}

export function readPacket(buf) {
  try {
    const j = JSON.parse(Buffer.from(buf).toString('utf8'))
    if (!j || j.aime !== 1 || (j.op !== 'hello' && j.op !== 'here')) return null
    return j
  } catch { return null }
}

export function helloPacket(nonce) {
  return Buffer.from(JSON.stringify({ aime: 1, op: 'hello', n: nonce }))
}

export function herePacket({ name, port, n }) {
  return Buffer.from(JSON.stringify({
    aime: 1, op: 'here', n,
    name: String(name || '').slice(0, 80),
    port: Number(port) || PEER_PORT
  }))
}

function lanAddress(ip) {
  return isLoopback(ip) || isPrivate(ip)
}

// Every address on this computer. A scan must not list or judge those.
export function discoveryOwnAddresses(ifaces = os.networkInterfaces()) {
  const out = new Set(['127.0.0.1', '0.0.0.0', '::1'])
  for (const list of Object.values(ifaces || {})) for (const n of list || []) {
    const ip = ipv4(n.address) || String(n.address || '')
    if (ip) out.add(ip)
  }
  return out
}

export function scanResponse(found, book = {}, own = discoveryOwnAddresses()) {
  const visible = (found || []).filter(item => item && !own.has(item.address))
  return {
    found: visible,
    savedPeers: book.savedPeers || [],
    lockouts: book.lockouts || [],
    moves: [],
    sameName: null,
  }
}

export function scanLan(timeoutMs = 1200, ownAddresses = discoveryOwnAddresses()) {
  return new Promise(resolve => {
    const sock = dgram.createSocket({ type: 'udp4', reuseAddr: true })
    const nonce = randomBytes(4).toString('hex')
    const found = new Map()
    let done = false
    const finish = () => {
      if (done) return
      done = true
      try { sock.close() } catch { /* already closed */ }
      resolve([...found.values()])
    }
    sock.on('error', finish)
    sock.on('message', (msg, rinfo) => {
      const j = readPacket(msg)
      if (!j || j.op !== 'here' || j.n !== nonce) return
      if (!lanAddress(rinfo.address)) return
      if (ownAddresses && ownAddresses.has(rinfo.address)) return
      const port = Number(j.port) || PEER_PORT
      const url = `https://${rinfo.address}:${port}`
      found.set(url, { name: String(j.name || ''), url, fingerprint: String(j.fp || ''), address: rinfo.address })
    })
    sock.bind(0, () => {
      try { sock.setBroadcast(true) } catch { /* some stacks refuse */ }
      sock.send(helloPacket(nonce), DISCOVERY_PORT, '255.255.255.255', () => {})
    })
    setTimeout(finish, timeoutMs)
  })
}

// Answers scans only while the caller says LAN access is on. Does not trust anyone.
export function startBeacon(getCfg) {
  const sock = dgram.createSocket({ type: 'udp4', reuseAddr: true })
  sock.on('error', () => {})
  sock.on('message', (msg, rinfo) => {
    const cfg = getCfg() || {}
    if (!cfg.peer?.enabled || !cfg.apiKey || cfg.peer?.scanning !== true) return
    const j = readPacket(msg)
    if (!j || j.op !== 'hello') return
    if (!lanAddress(rinfo.address)) return
    const pkt = herePacket({ name: cfg.nodeName, port: cfg.peer?.port || PEER_PORT, n: j.n })
    sock.send(pkt, rinfo.port, rinfo.address)
  })
  sock.bind(DISCOVERY_PORT, '0.0.0.0')
  return sock
}
