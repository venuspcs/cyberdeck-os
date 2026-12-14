// Pure checks for the local API and the one LAN peer port. No sockets here.
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { pairingAcceptable } from './pairing.mjs'

export const LOCAL_HOST = '127.0.0.1'
export const PEER_PORT = 8766
const PRIVATE = [[0x0a000000, 8], [0xac100000, 12], [0xc0a80000, 16], [0xa9fe0000, 16]]

export function ipv4(ip) {
  if (!ip) return ''
  return ip.startsWith('::ffff:') ? ip.slice(7) : ip
}
export function ipv4Int(ip) {
  const p = ipv4(ip).split('.')
  if (p.length !== 4) return null
  const n = p.map(Number)
  if (n.some(x => !Number.isInteger(x) || x < 0 || x > 255)) return null
  return ((n[0] << 24) | (n[1] << 16) | (n[2] << 8) | n[3]) >>> 0
}
function maskOf(bits) { return bits <= 0 ? 0 : (0xffffffff << (32 - bits)) >>> 0 }
export function inCidr(ip, base, bits) {
  const x = ipv4Int(ip), b = typeof base === 'number' ? base : ipv4Int(base)
  if (x == null || b == null || bits < 0 || bits > 32) return false
  const m = maskOf(bits)
  return (x & m) === (b & m)
}
export function isLoopback(ip) { const a = ipv4(ip); return a === '127.0.0.1' || ip === '::1' }
export function isPrivate(ip) {
  const x = ipv4Int(ip)
  if (x == null) return false
  return PRIVATE.some(([base, bits]) => (x & maskOf(bits)) === (base >>> 0 & maskOf(bits)))
}
export function localCidrs(ifaces = os.networkInterfaces()) {
  const out = []
  for (const list of Object.values(ifaces || {})) for (const n of list || []) {
    if ((n.family !== 'IPv4' && n.family !== 4) || !n.cidr) continue
    const [addr, bits] = n.cidr.split('/')
    out.push({ addr, bits: Number(bits), internal: !!n.internal })
  }
  return out
}
// Loopback, or a private address that sits on one of this machine's own subnets.
export function sourceAllowed(ip, ifaces) {
  if (isLoopback(ip)) return true
  if (!isPrivate(ip)) return false
  return localCidrs(ifaces).some(c => !c.internal && inCidr(ip, c.addr, c.bits))
}
export function loopbackBase(url) {
  try {
    const u = new URL(String(url).includes('://') ? url : 'http://' + url)
    if (u.protocol !== 'http:' && u.protocol !== 'https:') return false
    const h = (u.hostname || '').replace(/^\[|\]$/g, '').toLowerCase()
    return h === '127.0.0.1' || h === 'localhost' || h === '::1'
  } catch { return false }
}

export function normalizePeer(url) {
  const u = new URL(url)
  if (u.protocol !== 'https:') throw new Error('peer URL must be https')
  const port = u.port || String(PEER_PORT)
  return `https://${u.hostname}:${port}`
}
export function peerAllowlist(cfg) {
  const list = [...(cfg.peers?.allow || []), ...(cfg.peers?.static || [])]
  const out = []
  for (const item of list) { try { out.push(normalizePeer(item)) } catch { /* skip a bad entry */ } }
  return [...new Set(out)]
}
export function peerAllowed(cfg, url) {
  try { return peerAllowlist(cfg).includes(normalizePeer(url)) } catch { return false }
}
export function peerHostAllowed(cfg, ip) {
  if (!sourceAllowed(ip)) return false
  const hosts = peerAllowlist(cfg).map(u => { try { return new URL(u).hostname } catch { return '' } })
  if (isLoopback(ip)) return hosts.some(h => h === '127.0.0.1' || h === 'localhost' || h === '::1')
  return hosts.includes(ipv4(ip))
}
export function readOnlyJob(name, flag) {
  // 2.0: chat (scratch) jobs can write files in their own project folder. Read-only only when asked.
  return flag === true
}

// AIME's own harness folders stay out of the project list. A person's project named aime-notes still shows.
export function isListedProject(name) {
  const n = String(name || '')
  if (!n || n.startsWith('.')) return false
  if (/^aime-(?:[0-9a-f]{6,}|b\d+-|xrig)/i.test(n)) return false
  return true
}

export function peerPortEnabled(cfg) {
  // The port can listen before a peer is added. peerHostAllowed still refuses anyone not on the allowlist.
  return !!(pairingAcceptable(cfg.apiKey) && cfg.peer?.enabled === true)
}

// A peer address the user typed. Private LAN IPs only. Never a public host.
export function parsePeerInput(text) {
  let raw = String(text || '').trim()
  if (!raw) throw new Error('enter an address')
  if (!/^[a-z][a-z0-9+.-]*:\/\//i.test(raw)) raw = 'https://' + raw
  let u
  try { u = new URL(raw) } catch { throw new Error('that address is not valid') }
  if (u.protocol !== 'https:') throw new Error('use https, or a LAN IP and optional port')
  const host = (u.hostname || '').replace(/^\[|\]$/g, '')
  const ip = host === 'localhost' ? '127.0.0.1' : host
  if (!/^\d+\.\d+\.\d+\.\d+$/.test(ip)) throw new Error('use the other machine\'s LAN IP address')
  if (!isLoopback(ip) && !isPrivate(ip)) throw new Error('that address is not on a local network')
  const port = u.port || String(PEER_PORT)
  if (!/^\d+$/.test(port) || +port < 1 || +port > 65535) throw new Error('bad port')
  return `https://${ip}:${port}`
}

export function ownLanAddresses(ifaces = os.networkInterfaces()) {
  const out = []
  for (const list of Object.values(ifaces || {})) for (const n of list || []) {
    if ((n.family !== 'IPv4' && n.family !== 4) || n.internal) continue
    const ip = ipv4(n.address)
    if (ip && isPrivate(ip) && !isLoopback(ip)) out.push(ip)
  }
  return [...new Set(out)]
}

// What the Add peer dialog refuses before it saves. Loopback stays acceptable
// on the setup API so two AIME processes on one computer can still pair in tests.
export function peerTargetError(text, ownIps = ownLanAddresses(), { allowLoopback = false } = {}) {
  const raw = String(text || '').trim()
  const bare = raw.replace(/^[a-z][a-z0-9+.-]*:\/\//i, '').split('/')[0].toLowerCase()
  if (!bare.startsWith('[')) {
    const colon = bare.lastIndexOf(':')
    if (colon >= 0) {
      const portText = bare.slice(colon + 1)
      if (!/^\d+$/.test(portText) || Number(portText) < 1 || Number(portText) > 65535) return 'That port is not valid.'
    }
  }
  const hostOnly = bare.startsWith('[') ? bare.slice(1).split(']')[0] : bare.split(':')[0]
  if (!allowLoopback && (hostOnly === 'localhost' || hostOnly === '::1' || hostOnly === '127.0.0.1')) return 'That address is this computer (loopback).'
  let url
  try { url = parsePeerInput(raw) } catch (e) {
    const msg = String(e?.message || '')
    if (/bad port/i.test(msg)) return 'That port is not valid.'
    if (/local network|lan ip|not valid|enter an address/i.test(msg)) return /enter an address/i.test(msg) ? 'Enter an address.' : 'That address is not on a local network.'
    return msg || 'That address is not valid.'
  }
  const u = new URL(url)
  const ip = u.hostname === 'localhost' ? '127.0.0.1' : u.hostname
  const port = Number(u.port)
  if (!Number.isInteger(port) || port < 1 || port > 65535) return 'That port is not valid.'
  if (isLoopback(ip)) return allowLoopback ? '' : 'That address is this computer (loopback).'
  if (!isPrivate(ip)) return 'That address is not on a local network.'
  if ((ownIps || []).map(item => ipv4(item)).includes(ip)) return 'That address is this computer.'
  return ''
}
// A peer may use this machine's models. It may not start an agent job here unless remote jobs are on:
// "aime-agent/<project>", "aime" and "auto" all run a full agent job through agentCompletion.
export function agentModelId(id) {
  const text = String(id || '').trim()
  return text === 'aime' || text === 'auto' || text.startsWith('aime-agent/')
}
export function peerCompletionAllowed(model, { remoteJobs = false } = {}) {
  return remoteJobs === true || !agentModelId(model)
}
export function peerPathAllowed(p, { remoteJobs = false } = {}) {
  if (p === '/api/peer/info' || p === '/v1/models' || p === '/v1/chat/completions') return true
  if (remoteJobs && (p === '/api/jobs' || p.startsWith('/api/jobs/'))) return true
  if (p === '/api/peer/team-work' || p === '/api/peer/team-info') return true   // 2.8.6: shared Team tasks (paired peers only, TLS-PSK)
  return false
}

// git treats a leading dash as an option. Clone only a URL, after `--`.
export function safeRepoUrl(repo) {
  const s = String(repo || '').trim()
  if (!s || /[\0\r\n]/.test(s) || s.startsWith('-') || s.includes(' --')) throw new Error('bad repository')
  if (!/^https:\/\//.test(s)) throw new Error('bad repository')
  return s
}

export function resolveProjectDir(root, name) {
  const base = path.resolve(root)
  if (typeof name !== 'string' || !name || name.includes('\0')) throw new Error('bad project')
  const d = path.resolve(base, name)
  const rel = path.relative(base, d)
  if (rel === '' || rel.split(/[/\\]/).includes('..')) throw new Error('bad project')
  let anchor = base
  try { anchor = fs.realpathSync(base) } catch { return d }
  const outside = real => {
    const relReal = path.relative(anchor, real)
    return relReal.startsWith('..') || path.isAbsolute(relReal)
  }
  try {
    const real = fs.realpathSync(d)
    if (real === anchor || outside(real)) throw new Error('bad project')
    return real
  } catch (e) {
    if (e.message === 'bad project') throw e
  }
  try {
    const realParent = fs.realpathSync(path.dirname(d))
    if (outside(realParent)) throw new Error('bad project')
  } catch (e) {
    if (e.message === 'bad project') throw e
  }
  return d
}

// /proc/net/tcp lists the client socket as local=clientPort remote=serverPort, with that process's uid.
// The server's own row is the reverse and must not be used: it always shows this process.
export function clientUidFromProc(text, remotePort, localPort) {
  const hex = n => ':' + Number(n).toString(16).toUpperCase().padStart(4, '0')
  const localHex = hex(remotePort)
  const remoteHex = hex(localPort)
  for (const line of String(text || '').split('\n')) {
    const bits = line.trim().split(/\s+/)
    if (bits.length < 8 || !/^\d+:$/.test(bits[0])) continue
    const local = String(bits[1] || '').toUpperCase()
    const remote = String(bits[2] || '').toUpperCase()
    if (!local.endsWith(localHex) || !remote.endsWith(remoteHex)) continue
    const uid = Number(bits[7])
    if (Number.isInteger(uid) && uid >= 0) return uid
  }
  return null
}

export function readClientUid(remotePort, localPort) {
  if (!remotePort || !localPort) return null
  let text = ''
  for (const file of ['/proc/net/tcp', '/proc/net/tcp6']) {
    try { text += fs.readFileSync(file, 'utf8') + '\n' } catch { /* this kernel table is optional */ }
  }
  return clientUidFromProc(text, remotePort, localPort)
}

function headerHost(host) {
  if (!host) return ''
  if (host.startsWith('[')) { const m = host.match(/^\[([^\]]+)\](?::\d+)?$/); return m ? m[1] : host }
  return host.replace(/:\d+$/, '')
}
export function hostAllowed(hostHeader) {
  const h = headerHost(hostHeader || '').toLowerCase()
  return h === '127.0.0.1' || h === 'localhost' || h === '::1'
}
export function originAllowed(origin, hostHeader) {
  if (!origin) return true
  let u
  try { u = new URL(origin) } catch { return false }
  if (u.protocol !== 'http:' && u.protocol !== 'https:') return false
  if (!hostHeader) return false
  return u.host === hostHeader
}
// Browser pages on another origin cannot drive the loopback API. Non-browser clients send no Origin.
// The OAuth redirect is a top-level navigation from X, so the browser marks it cross-site.
// It is only the loopback callback, and the handler accepts it solely with a state value AIME just minted.
export function localGate(req) {
  if (req.method === 'GET' && req.path === '/api/x/oauth/callback') {
    if (!isLoopback(req.remoteAddress)) return { ok: false, status: 403, error: 'forbidden' }
    if (!hostAllowed(req.host)) return { ok: false, status: 403, error: 'forbidden host' }
    return { ok: true }
  }
  return requestAllowed(req)
}

// A request with no remote address is only trusted when the listener that accepted it was the Unix socket.
// A TCP client that resets its connection also shows no address, so the address alone proves nothing.
export function requestAllowed(req) {
  if (req.unix === true) return { ok: true }
  const remote = req.remoteAddress || ''
  if (!remote) return { ok: false, status: 403, error: 'forbidden' }
  if (!isLoopback(remote)) return { ok: false, status: 403, error: 'forbidden' }
  if (!hostAllowed(req.host)) return { ok: false, status: 403, error: 'forbidden host' }
  if (!originAllowed(req.origin, req.host)) return { ok: false, status: 403, error: 'forbidden origin' }
  if (req.secFetchSite === 'cross-site') return { ok: false, status: 403, error: 'forbidden origin' }
  return { ok: true }
}

export function readJsonBody(req, { maxBytes = 2_000_000, timeoutMs = 15_000 } = {}) {
  return new Promise((resolve, reject) => {
    let size = 0
    const chunks = []
    let done = false
    const fail = (status, message) => { if (done) return; done = true; clearTimeout(timer); req.pause?.(); const e = new Error(message); e.status = status; reject(e) }
    const timer = setTimeout(() => fail(408, 'request timeout'), timeoutMs)
    req.on('data', d => {
      size += d.length
      if (size > maxBytes) return fail(413, 'body too large')
      chunks.push(d)
    })
    req.on('end', () => {
      if (done) return
      done = true; clearTimeout(timer)
      const text = Buffer.concat(chunks).toString('utf8')
      if (!text) return resolve({})
      try { resolve(JSON.parse(text)) } catch { return fail(400, 'invalid JSON') }
    })
    req.on('error', e => { if (!done) { done = true; clearTimeout(timer); reject(e) } })
  })
}
