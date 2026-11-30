// The agent sandbox has no network. This bridges its loopback port to the host
// through a Unix socket that is bound into the project directory.
import fs from 'node:fs'
import net from 'node:net'
import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'

export function startUnixProxy(socketPath, port) {
  try { fs.unlinkSync(socketPath) } catch { /* fresh socket */ }
  const server = net.createServer(client => {
    const upstream = net.connect(port, '127.0.0.1')
    const drop = () => { client.destroy(); upstream.destroy() }
    upstream.on('connect', () => { client.pipe(upstream); upstream.pipe(client) })
    upstream.on('error', drop)
    client.on('error', drop)
  })
  server.listen(socketPath)
  return server
}

export function bridgeArgs(socketPath, port) {
  return [fileURLToPath(import.meta.url), '--inner', socketPath, String(port)]
}

function serveInner(socketPath, port, cmd, args) {
  const server = net.createServer(client => {
    const upstream = net.connect(socketPath)
    const drop = () => { client.destroy(); upstream.destroy() }
    upstream.on('error', drop)
    client.on('error', drop)
    client.pipe(upstream)
    upstream.pipe(client)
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
