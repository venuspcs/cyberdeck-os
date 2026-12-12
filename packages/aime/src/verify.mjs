// 2.0.3: AIME's own check of a finished coding job. A job is not done when the output is hardcoded, a placeholder,
// a config the target program cannot parse, or a program that was never run.
import fs from 'node:fs'
import path from 'node:path'

const NEEDS_LIVE = /\b(weather|forecast|temperature|stocks?|prices?|crypto|news|headlines|api|live|real[- ]time|current (?:data|conditions))\b/i
const NET = /\b(requests\.|urllib|http\.client|aiohttp|httpx|fetch\(|axios|curl\b|wget\b|socket\.|XMLHttpRequest|open-meteo|https?:\/\/)/i
const PLACEHOLDER = /\b(placeholder|dummy (?:data|value|result)|mock (?:data|result)|lorem ipsum|YOUR_API_KEY|your[_ -]api[_ -]key|not implemented|sample output)\b/i
const HARDCODED_RESULT = /(?:print|echo|console\.log)\s*\(?\s*f?["'][^"'\n]*\d+(?:\.\d+)?\s*°\s*[CF]/i
export const CODE_FILE = /\.(py|js|mjs|cjs|ts|sh|bash|lua|rb|go|pl)$/i
const RUNNER = /\b(python3?|node|bash|sh|lua|ruby|go run|perl|\.\/)/

function readSmall(file) {
  try { const st = fs.statSync(file); if (!st.isFile() || st.size > 400000) return ''; return fs.readFileSync(file, 'utf8') } catch { return '' }
}
export function isConkyConfig(rel) { return /(^|\/)(\.?conkyrc|[^/]*conky[^/]*\.(conf|lua|rc))$/i.test(rel) }
export function conkySyntaxOk(text) { return /\bconky\.config\s*=\s*\{/.test(text) && /\bconky\.text\s*=\s*\[(=*)\[/.test(text) }

// files: paths (absolute or relative to dir) that changed in this job
export function checkProject({ dir, task, files = [] }) {
  const problems = []
  const list = [...new Set(files)].map(f => ({ rel: path.isAbsolute(f) ? path.relative(dir, f) : f, abs: path.isAbsolute(f) ? f : path.join(dir, f) }))
    .map(f => ({ ...f, text: readSmall(f.abs) })).filter(f => f.text)
  const code = list.filter(f => CODE_FILE.test(f.rel))
  if (NEEDS_LIVE.test(task || '') && code.length && !code.some(f => NET.test(f.text))) problems.push('The task needs real data, but no code fetches anything, so the result is hardcoded.')
  for (const f of list) {
    const ph = f.text.match(PLACEHOLDER)
    if (ph) problems.push(`${f.rel} still has placeholder text ("${ph[0]}").`)
    if (CODE_FILE.test(f.rel) && HARDCODED_RESULT.test(f.text) && !NET.test(f.text)) problems.push(`${f.rel} prints a hardcoded result instead of real data.`)
    if (isConkyConfig(f.rel) && !conkySyntaxOk(f.text)) problems.push(`${f.rel} is not valid Conky syntax (Conky 1.10+ needs conky.config = { ... } and conky.text = [[ ... ]]).`)
  }
  return [...new Set(problems)]
}

// true when a successful command actually ran one of the changed programs
export function ranProgram(testRuns = [], files = []) {
  const names = files.filter(f => CODE_FILE.test(f)).map(f => path.basename(f))
  if (!names.length) return true
  return testRuns.some(r => r && r.ok && RUNNER.test(r.command || '') && names.some(n => String(r.command).includes(n)))
}
// 2.0.3: the job sandbox has no network. A run that only failed because it could not reach the internet
// is "could not verify live data", a warning, not a failure. Hardcoded/stub checks still apply.
export const NET_ERROR = /(Temporary failure in name resolution|Name or service not known|nodename nor servname|getaddrinfo (?:ENOTFOUND|EAI_AGAIN)|\bENOTFOUND\b|\bEAI_AGAIN\b|\bECONNREFUSED\b|\bENETUNREACH\b|\bEHOSTUNREACH\b|Network is unreachable|No route to host|Connection refused|Could not resolve host|Failed to resolve|requests\.exceptions\.(?:ConnectionError|ConnectTimeout|ReadTimeout|Timeout)|urllib\.error\.URLError|URLError|NewConnectionError|MaxRetryError|socket\.gaierror|gaierror|ConnectTimeoutError|ETIMEDOUT|fetch failed|curl: \((?:6|7|28)\))/i
export function isNetworkError(output) { return NET_ERROR.test(String(output || '')) }
// 'ran' = a changed program ran fine, 'network' = it only failed for lack of network, 'none' = never ran
export function runStatus(testRuns = [], files = []) {
  const names = files.filter(f => CODE_FILE.test(f)).map(f => path.basename(f))
  if (!names.length) return 'ran'
  const mine = testRuns.filter(r => r && RUNNER.test(r.command || '') && names.some(n => String(r.command).includes(n)))
  if (mine.some(r => r.ok)) return 'ran'
  if (mine.some(r => r.netErr)) return 'network'
  return 'none'
}
export const NO_NET_NOTE = "Couldn't verify live data: no network in the check sandbox. The program ran until it tried to reach the internet; run it yourself to see real output."
export const SMALL_MODEL_B = 4
