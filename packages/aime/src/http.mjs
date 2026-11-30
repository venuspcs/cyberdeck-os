// node:http POST with NO header/body timeouts. Node's built-in fetch (undici) aborts after 300 s without response
// headers, which crashed AIME when a CPU-bound model took longer than that to answer a non-streamed request.
import http from 'node:http'; import https from 'node:https'
const tracked = new Set()

export function trackAbort() {
  const ctrl = new AbortController()
  tracked.add(ctrl)
  ctrl.signal.addEventListener('abort', () => tracked.delete(ctrl), { once: true })
  return ctrl
}

export function abortTracked() {
  for (const ctrl of [...tracked]) ctrl.abort()
  tracked.clear()
}

export function post(url, headers, bodyObj, signal) {
  return new Promise((resolve, reject) => {
    const u = new URL(url), lib = u.protocol === 'https:' ? https : http, payload = Buffer.from(JSON.stringify(bodyObj))
    const req = lib.request(u, { method: 'POST', headers: { 'content-type': 'application/json', 'content-length': payload.length, ...headers }, timeout: 0 }, res => {
      let cached
      const read = () => cached || (cached = new Promise((ok, no) => { const c = []; res.on('data', d => c.push(d)); res.on('end', () => ok(Buffer.concat(c).toString())); res.on('error', no) }))
      resolve({ status: res.statusCode, ok: res.statusCode >= 200 && res.statusCode < 300, headers: res.headers, stream: res, text: read, json: async () => JSON.parse(await read() || '{}') })
    })
    const abort = () => { req.destroy(); reject(Object.assign(new Error('aborted'), { name: 'AbortError' })) }
    if (signal) {
      if (signal.aborted) return abort()
      signal.addEventListener('abort', abort, { once: true })
    }
    req.on('error', reject); req.setTimeout(0); req.end(payload)
  })
}
