// The one network port: TLS with a pre-shared pairing key. The key is never written on the wire.
import https from 'node:https'
import { hkdfSync } from 'node:crypto'
import { PEER_PORT, peerAllowed, sourceAllowed } from './guard.mjs'

export const PSK_CIPHERS = 'ECDHE-PSK-CHACHA20-POLY1305:ECDHE-PSK-AES256-CBC-SHA384'
const IDENTITY = 'aime'

export function pskFromKey(key) {
  const raw = String(key || '')
  if (!/^[0-9a-f]{64}$/.test(raw)) throw new Error('pairing key required')
  const buf = Buffer.from(raw, 'hex')
  return Buffer.from(hkdfSync('sha256', buf.subarray(0, 16), buf.subarray(16), 'aime-psk', 32))
}

const handshakeFails = new Map()
export function handshakeAllowed(ip, fails = handshakeFails) {
  return (fails.get(ip) || 0) < 8
}
export function noteHandshakeFailure(ip, fails = handshakeFails) {
  fails.set(ip, (fails.get(ip) || 0) + 1)
}

// Headers for a peer call. The pairing key must not appear here; TLS-PSK carries it.
export function peerHeaders(cfg, extra = {}) {
  const headers = { 'content-type': 'application/json', ...extra }
  if (headers.authorization || headers.Authorization) throw new Error('refusing to send the pairing key')
  return headers
}

function read(res) {
  let body
  const once = () => body || (body = new Promise((ok, no) => {
    const c = []; res.on('data', d => c.push(d)); res.on('end', () => ok(Buffer.concat(c).toString('utf8'))); res.on('error', no)
  }))
  return once
}

export function peerFetch(cfg, url, { method = 'GET', body = null, timeout = 8000, listed = true, signal = null } = {}) {
  const u = new URL(url)
  const origin = `${u.protocol}//${u.hostname}:${u.port || PEER_PORT}`
  if (!cfg.apiKey) return Promise.reject(new Error('pairing key required'))
  if (listed && !peerAllowed(cfg, origin)) return Promise.reject(new Error('peer not allowlisted'))
  if (!sourceAllowed(u.hostname === 'localhost' ? '127.0.0.1' : u.hostname)) return Promise.reject(new Error('peer address is not on this LAN'))
  const payload = body == null ? null : Buffer.from(typeof body === 'string' ? body : JSON.stringify(body))
  const headers = peerHeaders(cfg, payload ? { 'content-length': String(payload.length) } : {})
  const opts = {
    host: u.hostname, port: u.port || PEER_PORT, path: u.pathname + u.search, method,
    rejectUnauthorized: false, ciphers: PSK_CIPHERS, headers, ...(timeout > 0 ? { timeout } : {}),
    agent: new https.Agent({ maxCachedSessions: 0 }),
    pskCallback() { return { psk: pskFromKey(cfg.apiKey), identity: IDENTITY } }
  }
  if (!/^\d+\.\d+\.\d+\.\d+$/.test(u.hostname) && u.hostname !== 'localhost') opts.servername = u.hostname
  return new Promise((resolve, reject) => {
    if (signal?.aborted) { reject(Object.assign(new Error('aborted'), { name: 'AbortError' })); return }
    const req = https.request(opts, res => {
      const text = read(res)
      resolve({
        status: res.statusCode, ok: res.statusCode >= 200 && res.statusCode < 300, headers: res.headers, stream: res,
        text, json: async () => JSON.parse(await text() || '{}')
      })
    })
    req.on('error', reject)
    if (signal) signal.addEventListener('abort', () => { req.destroy(); reject(Object.assign(new Error('aborted'), { name: 'AbortError' })) }, { once: true })
    if (timeout > 0) req.on('timeout', () => { req.destroy(); reject(new Error('peer timeout. The other machine must allow TCP 8766 and UDP 8767 from this LAN only. Example: sudo ufw allow 8766/tcp and sudo ufw allow 8767/udp. Do not open them to the internet.')) })
    if (payload) req.write(payload)
    req.end()
  })
}

export function listenPeer(cfg, handler) {
  const server = https.createServer({
    ciphers: PSK_CIPHERS,
    pskCallback(socket, identity) {
      const ip = socket?.remoteAddress || ''
      if (!handshakeAllowed(ip)) return null
      if (!cfg.apiKey || identity !== IDENTITY) { noteHandshakeFailure(ip); return null }
      try { return pskFromKey(cfg.apiKey) } catch { noteHandshakeFailure(ip); return null }
    }
  }, handler)
  server.on('connection', sock => { if (!sourceAllowed(sock.remoteAddress)) sock.destroy() })
  server.listen(cfg.peer?.port || PEER_PORT, '0.0.0.0')
  return server
}
