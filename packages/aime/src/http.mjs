// node:http POST with NO header/body timeouts. Node's built-in fetch (undici) aborts after 300 s without response
// headers, which crashed AIME when a CPU-bound model took longer than that to answer a non-streamed request.
import http from 'node:http'; import https from 'node:https'
export function post(url, headers, bodyObj) {
  return new Promise((resolve, reject) => {
    const u = new URL(url), lib = u.protocol === 'https:' ? https : http, payload = Buffer.from(JSON.stringify(bodyObj))
    const req = lib.request(u, { method: 'POST', headers: { 'content-type': 'application/json', 'content-length': payload.length, ...headers }, timeout: 0 }, res => {
      let cached
      const read = () => cached || (cached = new Promise((ok, no) => { const c = []; res.on('data', d => c.push(d)); res.on('end', () => ok(Buffer.concat(c).toString())); res.on('error', no) }))
      resolve({ status: res.statusCode, ok: res.statusCode >= 200 && res.statusCode < 300, headers: res.headers, stream: res, text: read, json: async () => JSON.parse(await read() || '{}') })
    })
    req.on('error', reject); req.setTimeout(0); req.end(payload)
  })
}
