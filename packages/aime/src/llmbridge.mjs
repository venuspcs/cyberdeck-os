// The agent sandbox has no network. This bridges its loopback port to the host
// through a Unix socket that is bound into the project directory.
import fs from 'node:fs'
import net from 'node:net'
import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'

// Node rewrites /v1/../api and /v1/%2e%2e/api into /api before routing.
// Decide on the normalized path, and forward only that path.
export function normalizeLlmPath(rawTarget) {
  const target = String(rawTarget || '')
  const q = target.indexOf('?')
  const pathOnly = q === -1 ? target : target.slice(0, q)
  const query = q === -1 ? '' : target.slice(q)
  if (!pathOnly.startsWith('/') || pathOnly.includes('//')) return null
  if (/%2e|%2f|%5c/i.test(pathOnly)) return null
  let decoded
  try { decoded = decodeURIComponent(pathOnly) } catch { return null }
  if (decoded.includes('\\') || decoded.includes('\0') || decoded.includes('//')) return null
  const parts = decoded.split('/')
  if (parts[0] !== '') return null
  const kept = []
  for (let i = 1; i < parts.length; i++) {
    const part = parts[i]
    if (part === '' || part === '.' || part === '..') return null
    kept.push(part)
  }
  const normalized = `/${kept.join('/')}`
  if (!(normalized.startsWith('/llm/') || normalized.startsWith('/v1/'))) return null
  return normalized + query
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

function pipeAllowed(client, connectUpstream) {
  const chunks = []
  let size = 0
  const take = (buf) => {
    chunks.push(buf)
    size += buf.length
    const head = Buffer.concat(chunks).toString('utf8')
    if (!head.includes('\r\n\r\n') && size < 8192) return
    client.off('data', take)
    const rewritten = rewriteRequestHead(head)
    if (!rewritten) {
      client.end('HTTP/1.1 403 Forbidden\r\nConnection: close\r\nContent-Length: 9\r\n\r\nforbidden')
      return
    }
    const upstream = connectUpstream()
    const drop = () => { client.destroy(); upstream.destroy() }
    upstream.on('error', drop)
    client.on('error', drop)
    upstream.on('connect', () => {
      upstream.write(rewritten)
      client.pipe(upstream)
      upstream.pipe(client)
    })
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
