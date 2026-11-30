// Explicit LAN discovery. A scan lists machines; it never adds them.
// The pairing key is not in any packet. Only a short fingerprint is.
import dgram from 'node:dgram'
import { createHash, randomBytes } from 'node:crypto'
import { isLoopback, isPrivate, PEER_PORT } from './guard.mjs'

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

export function herePacket({ name, port, fp, n }) {
  return Buffer.from(JSON.stringify({
    aime: 1, op: 'here', n,
    name: String(name || '').slice(0, 80),
    port: Number(port) || PEER_PORT,
    fp: String(fp || '').slice(0, 16)
  }))
}

function lanAddress(ip) {
  return isLoopback(ip) || isPrivate(ip)
}

export function scanLan(timeoutMs = 1200) {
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
    if (!cfg.peer?.enabled || !cfg.apiKey) return
    const j = readPacket(msg)
    if (!j || j.op !== 'hello') return
    if (!lanAddress(rinfo.address)) return
    const pkt = herePacket({ name: cfg.nodeName, port: cfg.peer?.port || PEER_PORT, fp: keyFingerprint(cfg.apiKey), n: j.n })
    sock.send(pkt, rinfo.port, rinfo.address)
  })
  sock.bind(DISCOVERY_PORT, '0.0.0.0')
  return sock
}
