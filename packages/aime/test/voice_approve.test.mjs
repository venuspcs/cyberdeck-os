// A spoken turn must not approve a waiting plan. A typed one still does.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import http from 'node:http'
import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..')
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'aime-voice-'))
const sleep = ms => new Promise(r => setTimeout(r, ms))
const port = 22000 + Math.floor(Math.random() * 8000), mockPort = port + 1
const dirs = Object.fromEntries(['cfg', 'home', 'run', 'projects'].map(n => { const d = path.join(tmp, n); fs.mkdirSync(d, { mode: 0o700 }); return [n, d] }))
fs.writeFileSync(path.join(dirs.cfg, 'config.json'), JSON.stringify({
  nodeName: 'alpha', projectsRoot: dirs.projects, dsh: { bin: 'true' }, router: { marginGB: 0, kvGB: 0 }, catalog: { enabled: false }, plan: { delaySec: 120 }
}))
// A small model with a real size, so the planner fits it on a machine with little free memory.
const mockSrv = http.createServer((req, res) => {
  let buf = ''; req.on('data', c => { buf += c }); req.on('end', () => {
    res.setHeader('content-type', 'application/json')
    if (req.url.startsWith('/api/tags')) return res.end(JSON.stringify({ models: [{ name: 'qwen2.5-coder:1.5b', size: 1e9, details: { parameter_size: '1.5B' }, capabilities: ['completion', 'tools'] }] }))
    if (req.url.startsWith('/api/ps')) return res.end(JSON.stringify({ models: [] }))
    if (req.url.startsWith('/api/version')) return res.end(JSON.stringify({ version: '0.9.0' }))
    if (req.url.startsWith('/v1/chat/completions')) return res.end(JSON.stringify({ choices: [{ message: { role: 'assistant', content: 'Hello' }, finish_reason: 'stop' }] }))
    res.end('{}')
  })
})
await new Promise(r => mockSrv.listen(mockPort, '127.0.0.1', r))
const mock = { kill: () => mockSrv.close() }
const child = spawn(process.execPath, ['src/server.mjs'], { cwd: ROOT, stdio: 'ignore',
  env: { ...process.env, AIME_CONFIG_DIR: dirs.cfg, AIME_DATA_DIR: path.join(tmp, 'data'), AIME_JOBS_DIR: path.join(tmp, 'jobs'), AIME_PORT: String(port), HOME: dirs.home, XDG_RUNTIME_DIR: dirs.run, AIME_OLLAMA_URL: `http://127.0.0.1:${mockPort}/v1` } })
const base = `http://127.0.0.1:${port}`
let token = ''
const api = (p, body, ms = 4000) => fetch(base + p, { method: body ? 'POST' : 'GET', signal: AbortSignal.timeout(ms),
  headers: { authorization: 'Bearer ' + token, ...(body ? { 'content-type': 'application/json' } : {}) }, body: body ? JSON.stringify(body) : undefined })
const say = async (content, voice) => {
  try { return await (await api('/v1/chat/completions', { model: 'aime-agent/poc', messages: [{ role: 'user', content }], ...(voice ? { aime_voice: true } : {}) })).text() } catch { return '' }
}
const status = async id => (await (await api('/api/jobs/' + id)).json()).status
try {
  for (let i = 0; i < 80 && !token; i++) { try { token = fs.readFileSync(path.join(dirs.run, 'aime', 'api-token'), 'utf8').trim(); await api('/api/status') } catch { token = ''; await sleep(150) } }
  assert.ok(token, 'daemon did not come up')
  const made = await (await api('/api/jobs', { project: 'poc', task: 'write hello.py that prints hello' })).json()
  assert.ok(made.id, 'no job was created: ' + JSON.stringify(made))
  await sleep(800)
  const first = await (await api('/api/jobs/' + made.id)).json()
  if (first.status === 'error' && process.platform !== 'linux') { console.log('skip spoken approval (the planner reads free memory on Linux only)'); child.kill('SIGKILL'); mock.kill('SIGKILL'); process.exit(0) }
  assert.equal(first.status, 'pending', 'the job should wait at its plan: ' + JSON.stringify(first.events))

  for (const word of ['go', 'yes', 'okay', 'go ahead', 'download', 'exclude qwen2.5-coder:1.5b']) {
    const reply = await say(word, true)
    await sleep(200)
    assert.equal(await status(made.id), 'pending', `spoken "${word}" changed the waiting job: ${reply.slice(0, 200)}`)
    const all = await (await api('/api/jobs')).json()
    assert.equal(all.length, 1, `spoken "${word}" started another job`)
  }
  assert.match(await say('go', true), /by voice/, 'the spoken reply says why nothing happened')


  await say('go', false)
  let after = 'pending'
  for (let i = 0; i < 30 && after === 'pending'; i++) { await sleep(150); after = await status(made.id) }
  assert.notEqual(after, 'pending', 'a typed go still approves the plan')

  // A spoken go after an offer to build must not start a new job either.
  const offer = { model: 'aime-agent/poc', aime_voice: true, messages: [
    { role: 'user', content: 'make a tiny calculator app' },
    { role: 'assistant', content: 'Want me to build that calculator app for you?' },
    { role: 'user', content: 'go ahead' }] }
  let offered = ''
  try { offered = await (await api('/v1/chat/completions', offer)).text() } catch { /* counted below */ }
  await sleep(300)
  assert.equal((await (await api('/api/jobs')).json()).length, 1, 'a spoken go after a build offer started a job: ' + offered.slice(0, 200))
  offer.aime_voice = false
  await api('/v1/chat/completions', offer).then(r => r.text()).catch(() => '')
  await sleep(300)
  assert.equal((await (await api('/api/jobs')).json()).length, 2, 'a typed go after a build offer still starts the job')
  console.log('PASS spoken turns do not approve a waiting plan')
} finally { child.kill('SIGKILL'); mock.kill('SIGKILL') }
process.exit(0)
