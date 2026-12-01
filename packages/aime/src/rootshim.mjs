// Stand-in for sudo / pkexec / su / doas / sudoedit on the agent's PATH. It NEVER escalates: it only files a request that the user
// can approve in the AIME app (which then asks for the password via an interactive pkexec prompt, every time). Exit 126 = not run.
import http from 'node:http'
const [tool, ...argv] = process.argv.slice(2)
const api = process.env.AIME_ROOT_URL, job = process.env.AIME_JOB_ID, jobToken = process.env.AIME_JOB_TOKEN || ''
const note = `${tool}: BLOCKED. AIME agents never run as root and cannot escalate.`
const fail = extra => { console.error(note + (extra || ' Ask the user to run the command themselves.')); process.exit(126) }
if (!api) fail()
const body = JSON.stringify({ job, tool, argv })
let settled = false
const finish = (ok) => {
  if (settled) return
  settled = true
  if (!ok) return fail(' (could not reach the AIME app to ask the user)')
  console.error(`${note} A request to run \`${tool} ${argv.join(' ')}\` was sent to the user for approval in the AIME app. It has NOT run. Do not retry; continue with read-only checks and list this as a recommendation.`)
  process.exit(126)
}
const req = http.request(api + '/api/root-requests', { method: 'POST', headers: { 'content-type': 'application/json', 'content-length': Buffer.byteLength(body), 'x-aime-job': jobToken }, timeout: 3000 }, res => {
  const ok = res.statusCode >= 200 && res.statusCode < 300
  res.resume()
  res.on('aborted', () => finish(false))
  res.on('end', () => finish(ok))
  res.on('close', () => finish(ok && settled ? ok : false))
})
req.on('error', () => finish(false))
req.on('timeout', () => { req.destroy(); finish(false) })
req.end(body)
