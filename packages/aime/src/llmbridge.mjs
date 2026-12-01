// The agent sandbox has no network. This bridges its loopback port to the host
// through a Unix socket that is bound into the project directory.
import fs from 'node:fs'
import net from 'node:net'
import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'

export function llmRequestAllowed(head) {
  const line = String(head).split('\r\n', 1)[0]
  const match = /^(?:GET|POST|HEAD) (\S+)/.exec(line)
  if (!match) return false
  const path = match[1].split('?')[0]
  return path.startsWith('/llm/') || path.startsWith('/v1/')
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
    if (!llmRequestAllowed(head)) {
      client.end('HTTP/1.1 403 Forbidden\r\nConnection: close\r\nContent-Length: 9\r\n\r\nforbidden')
      return
    }
    const upstream = connectUpstream()
    const drop = () => { client.destroy(); upstream.destroy() }
    upstream.on('error', drop)
    client.on('error', drop)
    upstream.on('connect', () => {
      upstream.write(Buffer.concat(chunks))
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
