// AIME 2.9.7: open a whole ZIM in a full browser. Each opened ZIM gets its own kiwix-serve process on 127.0.0.1
// (loopback only, offline, started on demand, ends with AIME). kiwix-serve serves zimit/warc2zim ZIMs (JavaScript + service worker) correctly.
import fs from 'node:fs'; import path from 'node:path'; import net from 'node:net'; import http from 'node:http'; import { spawn } from 'node:child_process'

const MAX_SERVERS = 4
const running = new Map()   // zim file -> { proc, port, url, name, started }

export function findKiwixServe(env = process.env, exists = fs.existsSync) {
  const cands = [env.AIME_KIWIX_SERVE, '/app/bin/kiwix-serve', '/app/lib/aime/bin/kiwix-serve']
  for (const d of String(env.PATH || '').split(path.delimiter)) if (d) cands.push(path.join(d, 'kiwix-serve'))
  for (const c of cands) { if (c && path.isAbsolute(c) && exists(c)) return c }
  return ''
}

export function kiwixArgs(file, port, parentPid) {
  return ['--address', '127.0.0.1', '--port', String(port), '--threads', '4', '--blockexternal', '--nolibrarybutton', '--attachToProcess', String(parentPid), file]
}

export function freePort() {
  return new Promise((resolve, reject) => {
    const s = net.createServer(); s.unref(); s.on('error', reject)
    s.listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => resolve(p)) })
  })
}

function httpGet(port, p, timeoutMs = 2000) {
  return new Promise(resolve => {
    const r = http.get({ host: '127.0.0.1', port, path: p, timeout: timeoutMs }, res => {
      const ch = []; res.on('data', d => { if (Buffer.concat(ch).length < 2e6) ch.push(d) }); res.on('end', () => resolve({ status: res.statusCode, body: Buffer.concat(ch).toString('utf8') }))
    })
    r.on('timeout', () => { r.destroy(); resolve(null) }); r.on('error', () => resolve(null))
  })
}

// kiwix-serve names the book after the ZIM file name; the catalog has the exact content path.
export function bookNameFrom(catalogXml, file) {
  const m = /href="\/content\/([^"\/?#]+)"/.exec(String(catalogXml || ''))
  return m ? decodeURIComponent(m[1]) : path.basename(file).replace(/\.zim$/i, '')
}
export const viewerUrl = (port, name) => 'http://127.0.0.1:' + port + '/viewer#' + encodeURIComponent(name)

export function stopAll() { for (const [, s] of running) { try { s.proc.kill('SIGTERM') } catch { /* gone */ } } running.clear() }
export function running_() { return [...running.entries()].map(([file, s]) => ({ file, port: s.port, name: s.name })) }

// opts.bin / opts.args allow tests to use a stand-in server.
export async function serveZim(file, opts = {}) {
  const bin = opts.bin || findKiwixServe()
  if (!bin) throw new Error('The ZIM web server (kiwix-serve) is not part of this install.')
  const have = running.get(file)
  if (have && have.proc.exitCode === null && !have.proc.killed) { have.last = Date.now(); return { url: have.url, port: have.port, name: have.name, reused: true } }
  running.delete(file)
  while (running.size >= MAX_SERVERS) {   // keep the number of servers small: stop the one used longest ago
    const oldest = [...running.entries()].sort((a, b) => a[1].last - b[1].last)[0]; try { oldest[1].proc.kill('SIGTERM') } catch { /* gone */ } running.delete(oldest[0])
  }
  let lastErr = 'it did not start'
  for (let attempt = 0; attempt < 2; attempt++) {
    const port = await freePort()
    const args = (opts.args || kiwixArgs)(file, port, process.pid)
    const proc = spawn(bin, args, { stdio: ['ignore', 'ignore', 'pipe'] })
    let err = ''; proc.stderr.on('data', d => { if (err.length < 2000) err += d }); proc.on('error', e => { err += String(e.message || e) })
    const deadline = Date.now() + (opts.startTimeoutMs || 20000); let cat = null
    while (Date.now() < deadline && proc.exitCode === null) {
      const r = await httpGet(port, '/catalog/v2/entries'); if (r && r.status === 200) { cat = r; break }
      await new Promise(r2 => setTimeout(r2, 150))
    }
    if (cat) {
      const name = bookNameFrom(cat.body, file), entry = { proc, port, name, url: viewerUrl(port, name), last: Date.now() }
      running.set(file, entry); proc.on('exit', () => { if (running.get(file) === entry) running.delete(file) })
      return { url: entry.url, port, name }
    }
    try { proc.kill('SIGTERM') } catch { /* gone */ }
    lastErr = (err.trim().split('\n').pop() || 'it did not start').slice(0, 200)
  }
  throw new Error('Could not start the ZIM web server: ' + lastErr)
}
process.on('exit', stopAll)
