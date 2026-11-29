// Stand-in for sudo / pkexec / su / doas / sudoedit on the agent's PATH. It NEVER escalates: it only files a request that the user
// can approve in the AIME app (which then asks for the password via an interactive pkexec prompt, every time). Exit 126 = not run.
import http from 'node:http'
const [tool, ...argv] = process.argv.slice(2)
const api = process.env.AIME_API, job = process.env.AIME_JOB_ID
const note = `${tool}: BLOCKED. AIME agents never run as root and cannot escalate.`
if (!api) { console.error(note + ' Ask the user to run the command themselves.'); process.exit(126) }
const body = JSON.stringify({ job, tool, argv })
const req = http.request(api + '/api/root-requests', { method: 'POST', headers: { 'content-type': 'application/json', 'content-length': Buffer.byteLength(body) }, timeout: 3000 }, res => {
  res.resume(); res.on('end', () => { console.error(`${note} A request to run \`${tool} ${argv.join(' ')}\` was sent to the user for approval in the AIME app. It has NOT run. Do not retry; continue with read-only checks and list this as a recommendation.`); process.exit(126) })
})
req.on('error', () => { console.error(note + ' (could not reach the AIME app to ask the user)'); process.exit(126) })
req.on('timeout', () => { req.destroy() }); req.end(body)
