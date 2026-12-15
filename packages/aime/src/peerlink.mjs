// The one network port: TLS with a pre-shared pairing key. The key is never written on the wire.
import https from 'node:https'
import { hkdfSync } from 'node:crypto'
import { PEER_PORT, ipv4, peerAllowed, sourceAllowed } from './guard.mjs'

export const PSK_CIPHERS = 'ECDHE-PSK-CHACHA20-POLY1305:ECDHE-PSK-AES256-CBC-SHA384'
// TLS 1.3 always enables its own (certificate) cipher suites, whatever `ciphers` says, so a TLS 1.3
// handshake could complete without the pairing key. Both ends are pinned to TLS 1.2, where the only
// suites offered are the PSK ones above, so a handshake can only finish with the shared key.
export const PEER_TLS = Object.freeze({ minVersion: 'TLSv1.2', maxVersion: 'TLSv1.2', ciphers: PSK_CIPHERS })
const PSK_NAMES = new Set(PSK_CIPHERS.split(':'))

// True only for a finished handshake that used one of the PSK suites on TLS 1.2.
export function pskSession(sock) {
  try {
    const c = sock?.getCipher?.()
    return !!c && PSK_NAMES.has(c.name) && sock.getProtocol?.() === 'TLSv1.2'
  } catch { return false }
}
const IDENTITY = 'aime'

export function pskFromKey(key) {
  const raw = String(key || '')
  if (!/^[0-9a-f]{64}$/.test(raw)) throw new Error('pairing key required')
  const buf = Buffer.from(raw, 'hex')
  return Buffer.from(hkdfSync('sha256', buf.subarray(0, 16), buf.subarray(16), 'aime-psk', 32))
}

const LOCK_MS = 10 * 60 * 1000
const LOCK_MAX = 8
const handshakeFails = new Map()

export function canonIp(ip) {
  return ipv4(ip) || String(ip || '')
}

function freshFailure(rec, now) {
  if (rec == null) return null
  const row = typeof rec === 'number' ? { count: rec, firstAt: now } : rec
  if (!row || !Number.isFinite(row.firstAt) || now - row.firstAt >= LOCK_MS) return null
  return { count: row.count || 0, firstAt: row.firstAt }
}

export function handshakeAllowed(ip, fails = handshakeFails, now = Date.now()) {
  const key = canonIp(ip)
  const row = freshFailure(fails.get(key), now)
  if (!row) { if (fails.has(key)) fails.delete(key); return true }
  return row.count < LOCK_MAX
}

export function noteHandshakeFailure(ip, fails = handshakeFails, now = Date.now()) {
  const key = canonIp(ip)
  const row = freshFailure(fails.get(key), now)
  if (!row) fails.set(key, { count: 1, firstAt: now })
  else fails.set(key, { count: row.count + 1, firstAt: row.firstAt })
}

export function noteHandshakeSuccess(ip, fails = handshakeFails) {
  fails.delete(canonIp(ip))
}

export function clearHandshakeFailures(fails = handshakeFails) {
  fails.clear()
}

export function lockedOutPeers(fails = handshakeFails, now = Date.now()) {
  const out = []
  for (const [ip, rec] of [...fails.entries()]) {
    const row = freshFailure(rec, now)
    if (!row) { fails.delete(ip); continue }
    if (row.count < LOCK_MAX) continue
    const minutes = Math.max(1, Math.ceil((LOCK_MS - (now - row.firstAt)) / 60000))
    out.push({
      ip,
      minutes,
      message: `Too many failed tries from ${ip}. Try again in ${minutes} minutes.`
    })
  }
  return out
}

export function peerFailureKind(err) {
  const code = String(err?.code || '')
  const msg = String(err?.message || '')
  const blob = `${code} ${msg}`
  if (['ECONNREFUSED', 'EHOSTUNREACH', 'ENETUNREACH', 'EHOSTDOWN', 'ENOTFOUND', 'EAI_AGAIN', 'ETIMEDOUT', 'ECONNRESET'].includes(code)) return 'unreachable'
  if (/socket hang up/i.test(msg)) return 'unreachable'
  if (/peer timeout|^timeout/i.test(msg) && !/ssl|tls|handshake/i.test(msg)) return 'unreachable'
  if (code.startsWith('ERR_SSL') || /handshake|ssl|tls|psk|eproto|wrong version|bad record|decryption failed|alert /i.test(blob)) return 'mismatch'
  return 'unreachable'
}

export function peerResultMessage({ ok = false, name = '', reason = '' } = {}) {
  if (ok) return `Connected to ${name || 'the other machine'}`
  if (reason === 'mismatch') return "AIME answered but the pairing code doesn't match"
  return 'Nothing answered at that address (is AIME open there, and is port 8766 allowed?)'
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
    // rejectUnauthorized is off because the PSK suites carry no certificate to check. The pairing key is
    // what authenticates the other side, and PEER_TLS leaves no suite that works without it.
    rejectUnauthorized: false, ...PEER_TLS, headers, ...(timeout > 0 ? { timeout } : {}),
    agent: new https.Agent({ maxCachedSessions: 0, ...PEER_TLS }),
    pskCallback() { return { psk: pskFromKey(cfg.apiKey), identity: IDENTITY } }
  }
  if (!/^\d+\.\d+\.\d+\.\d+$/.test(u.hostname) && u.hostname !== 'localhost') opts.servername = u.hostname
  return new Promise((resolve, reject) => {
    if (signal?.aborted) { reject(Object.assign(new Error('aborted'), { name: 'AbortError' })); return }
    const req = https.request(opts, res => {
      if (!pskSession(res.socket)) { res.destroy(); reject(new Error('peer did not use the pairing key (TLS-PSK)')); return }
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
  const counted = new WeakSet()
  const server = https.createServer({
    ...PEER_TLS,
    pskCallback(socket, identity) {
      const ip = socket?.remoteAddress || ''
      if (!handshakeAllowed(ip)) return null
      if (!cfg.apiKey || identity !== IDENTITY) {
        noteHandshakeFailure(ip)
        if (socket) counted.add(socket)
        return null
      }
      try { return pskFromKey(cfg.apiKey) } catch {
        noteHandshakeFailure(ip)
        if (socket) counted.add(socket)
        return null
      }
    }
  }, handler)
  server.on('secureConnection', sock => {
    if (!pskSession(sock)) { sock.destroy(); return }   // only a handshake that used the pairing key
    noteHandshakeSuccess(sock?.remoteAddress || '')
  })
  server.on('tlsClientError', (_err, sock) => {
    if (!sock || counted.has(sock)) return
    const ip = sock.remoteAddress || ''
    if (!handshakeAllowed(ip)) return
    noteHandshakeFailure(ip)
  })
  server.on('connection', sock => { if (!sourceAllowed(sock.remoteAddress)) sock.destroy() })
  server.listen(cfg.peer?.port || PEER_PORT, '0.0.0.0')
  return server
}
