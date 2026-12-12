// The agent sandbox has no network. This bridges its loopback port to the host
// through a Unix socket that is bound into the project directory.
import fs from 'node:fs'
import net from 'node:net'
import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'

// Allow only paths the real model routes use. No percent-encoding, so a
// second decode in Node cannot turn the path into /api.
const PATH_CHARS = /^[A-Za-z0-9/_.:-]+$/
export function normalizeLlmPath(rawTarget) {
  const target = String(rawTarget || '')
  const q = target.indexOf('?')
  const pathOnly = q === -1 ? target : target.slice(0, q)
  const query = q === -1 ? '' : target.slice(q)
  if (!pathOnly.startsWith('/')) return null
  // 2.0.1: a space in a project name ("Weather Gadget") arrives as %20. Allow exactly that one escape.
  const probe = pathOnly.replace(/%20/g, '_')
  if (probe.includes('%') || probe.includes('\\') || probe.includes('//')) return null
  if (probe.split('/').includes('..')) return null
  if (!PATH_CHARS.test(probe)) return null
  let pathname
  try { pathname = new URL(pathOnly, 'http://x').pathname } catch { return null }
  if (pathname !== pathOnly) return null
  if (!(pathname.startsWith('/llm/') || pathname.startsWith('/v1/'))) return null
  return pathname + query
}

export function rewriteRequestHead(head) {
  const text = String(head)
  const end = text.indexOf('\r\n')
  const line = end === -1 ? text : text.slice(0, end)
  const match = /^(GET|POST|HEAD) (\S+) (HTTP\/\d\.\d)$/.exec(line)
  if (!match) return null
  const path = normalizeLlmPath(match[2])
  if (!path) return null
  const rest = end === -1 ? '' : text.slice(end)
  return `${match[1]} ${path} ${match[3]}${rest}`
}

export function llmRequestAllowed(head) {
  return rewriteRequestHead(String(head).split('\r\n', 1)[0]) !== null
}

export const MAX_HEAD = 16384
export const MAX_BODY = 64 * 1024 * 1024
const TOKEN = /^[!#$%&'*+.^_`|~0-9A-Za-z-]+$/
// Headers the bridge drops and sets itself. Whatever the agent sends, the upstream sees one
// request on a connection that closes after its response.
const HOP = new Set(['connection', 'keep-alive', 'proxy-connection', 'transfer-encoding', 'te', 'upgrade', 'trailer', 'expect', 'content-length'])

// One whole request head: request line plus headers, ending in a blank line.
// Returns { head, bodyLength } with a rewritten head, or null to refuse.
export function parseRequestHead(text) {
  const raw = String(text)
  const end = raw.indexOf('\r\n\r\n')
  if (end === -1) return null
  const block = raw.slice(0, end)
  // Bare CR or bare LF is how one request gets read as two by different parsers.
  if (/\r(?!\n)|(?<!\r)\n/.test(block)) return null
  const lines = block.split('\r\n')
  const first = rewriteRequestHead(lines[0])
  if (!first) return null
  let length = null
  const kept = []
  for (const line of lines.slice(1)) {
    const i = line.indexOf(':')
    if (i <= 0) return null
    const name = line.slice(0, i)
    if (!TOKEN.test(name)) return null
    const value = line.slice(i + 1).trim()
    if (/[\0\r\n]/.test(value)) return null
    const lower = name.toLowerCase()
    if (lower === 'transfer-encoding' || lower === 'upgrade' || lower === 'expect') return null
    if (lower === 'content-length') {
      if (length !== null || !/^\d{1,10}$/.test(value)) return null
      length = Number(value)
      continue
    }
    if (HOP.has(lower)) continue
    kept.push(`${name}: ${value}`)
  }
  const method = first.slice(0, first.indexOf(' '))
  if (length === null) length = 0
  if (length > MAX_BODY) return null
  if (method !== 'POST' && length !== 0) return null
  const head = [first, ...kept, `Content-Length: ${length}`, 'Connection: close', '', ''].join('\r\n')
  return { head, bodyLength: length, headBytes: Buffer.byteLength(raw.slice(0, end + 4)) }
}

// Exactly one request per connection. The head is checked and rebuilt, the body is passed
// on up to its Content-Length, and anything after that (a second, pipelined request) is dropped.
function pipeAllowed(client, connectUpstream) {
  let buf = Buffer.alloc(0)
  let done = false
  const refuse = (status = '403 Forbidden') => {
    if (done) return
    done = true
    client.off('data', take)
    client.end(`HTTP/1.1 ${status}\r\nConnection: close\r\nContent-Length: 9\r\n\r\nforbidden`)
  }
  const take = (chunk) => {
    buf = Buffer.concat([buf, chunk])
    const at = buf.indexOf('\r\n\r\n')
    const seenHead = (at === -1 ? buf : buf.subarray(0, at)).toString('latin1').replace(/\r$/, '')
    if (/\r(?!\n)|(?<!\r)\n/.test(seenHead)) return refuse()
    if (at === -1) {
      if (buf.length > MAX_HEAD) refuse('431 Request Header Fields Too Large')
      return
    }
    if (at + 4 > MAX_HEAD) return refuse('431 Request Header Fields Too Large')
    client.off('data', take)
    done = true
    const parsed = parseRequestHead(buf.subarray(0, at + 4).toString('latin1'))
    if (!parsed) { done = false; return refuse() }
    let left = parsed.bodyLength
    const first = buf.subarray(at + 4, at + 4 + left)
    left -= first.length
    const upstream = connectUpstream()
    const drop = () => { client.destroy(); upstream.destroy() }
    upstream.on('error', drop)
    client.on('error', drop)
    client.pause()
    upstream.on('connect', () => {
      upstream.write(parsed.head)
      if (first.length) upstream.write(first)
      // The rest of the body, and nothing past it. The client gets no more say after that.
      const more = (chunk) => {
        if (left <= 0) return
        const part = chunk.subarray(0, left)
        left -= part.length
        upstream.write(part)
        if (left <= 0) { client.off('data', more); client.pause() }
      }
      if (left > 0) { client.on('data', more); client.resume() }
      upstream.pipe(client)
    })
    upstream.on('end', () => client.end())
  }
  client.on('data', take)
  client.on('error', () => client.destroy())
}

export function startUnixProxy(socketPath, port) {
  try { fs.unlinkSync(socketPath) } catch { /* fresh socket */ }
  const server = net.createServer(client => {
    pipeAllowed(client, () => net.connect(port, '127.0.0.1'))
  })
  server.listen(socketPath)
  return server
}

export function bridgeArgs(socketPath, port) {
  return [fileURLToPath(import.meta.url), '--inner', socketPath, String(port)]
}

function serveInner(socketPath, port, cmd, args) {
  const server = net.createServer(client => {
    pipeAllowed(client, () => net.connect(socketPath))
  })
  server.listen(port, '127.0.0.1', () => {
    const child = spawn(cmd, args, { stdio: 'inherit' })
    child.on('exit', (code) => {
      server.close()
      process.exit(code ?? 1)
    })
  })
}

if (process.argv[1] === fileURLToPath(import.meta.url) && process.argv[2] === '--inner') {
  const sock = process.argv[3]
  const port = Number(process.argv[4])
  const cmd = process.argv[5]
  serveInner(sock, port, cmd, process.argv.slice(6))
}
