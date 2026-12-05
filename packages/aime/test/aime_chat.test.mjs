import assert from 'node:assert/strict'
import fs from 'node:fs'
import http from 'node:http'
import os from 'node:os'
import path from 'node:path'
import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const live = fs.mkdtempSync(path.join(os.tmpdir(), 'aime-chat-'))
const runtime = path.join(live, 'run')
const jobsDir = path.join(live, 'jobs')
const projects = path.join(live, 'projects')
for (const dir of [path.join(live, 'cfg'), path.join(live, 'data'), runtime, path.join(live, 'home'), jobsDir, projects]) fs.mkdirSync(dir, { recursive: true })

const seen = []
const ollama = http.createServer((req, res) => {
  let buf = ''
  req.on('data', c => { buf += c })
  req.on('end', () => {
    if (req.url.startsWith('/api/tags')) {
      res.setHeader('content-type', 'application/json')
      res.end(JSON.stringify({ models: [
        { name: 'llama3.2:3b', size: 2e9, details: { parameter_size: '3B' }, capabilities: ['completion', 'tools'] },
        { name: 'qwen3.5:2b', size: 1.4e9, details: { parameter_size: '2B' }, capabilities: ['completion', 'tools'] },
      ] }))
      return
    }
    if (req.url.startsWith('/api/ps')) {
      res.setHeader('content-type', 'application/json')
      res.end(JSON.stringify({ models: [] }))
      return
    }
    if (req.url.startsWith('/v1/chat/completions')) {
      const body = JSON.parse(buf || '{}')
      seen.push(body)
      res.setHeader('content-type', 'application/json')
      res.end(JSON.stringify({ choices: [{ message: { role: 'assistant', content: 'Hello' } }] }))
      return
    }
    res.statusCode = 200
    res.end('{}')
  })
})
await new Promise(resolve => ollama.listen(0, '127.0.0.1', resolve))
const ollamaPort = ollama.address().port

fs.writeFileSync(path.join(live, 'cfg', 'config.json'), JSON.stringify({
  plan: { delaySec: 30, askOnSuggestions: false },
  catalog: { enabled: false },
  balance: { enabled: false },
  projectsRoot: projects,
  defaultModel: { provider: 'auto', model: 'auto' },
}))

function freePort() {
  return new Promise(resolve => {
    const srv = http.createServer()
    srv.listen(0, '127.0.0.1', () => {
      const port = srv.address().port
      srv.close(() => resolve(port))
    })
  })
}
const port = await freePort()
const peerPort = await freePort()
const child = spawn(process.execPath, ['src/server.mjs'], {
  cwd: ROOT,
  env: {
    ...process.env,
    AIME_PORT: String(port),
    AIME_PEER_PORT: String(peerPort),
    AIME_CONFIG_DIR: path.join(live, 'cfg'),
    AIME_DATA_DIR: path.join(live, 'data'),
    AIME_JOBS_DIR: jobsDir,
    AIME_OLLAMA_URL: `http://127.0.0.1:${ollamaPort}/v1`,
    AIME_CATALOG_OFFLINE: '1',
    AIME_NODE_NAME: 'chatbox',
    XDG_RUNTIME_DIR: runtime,
    HOME: path.join(live, 'home'),
  },
})
child.stderr?.on('data', () => {})
child.stdout?.on('data', () => {})

function token() {
  return fs.readFileSync(path.join(runtime, 'aime', 'api-token'), 'utf8').trim()
}
function call(pathname, body) {
  const payload = body == null ? null : JSON.stringify(body)
  return new Promise((resolve, reject) => {
    const headers = { authorization: 'Bearer ' + token() }
    if (payload) {
      headers['content-type'] = 'application/json'
      headers['content-length'] = Buffer.byteLength(payload)
    }
    const req = http.request({ host: '127.0.0.1', port, path: pathname, method: body == null ? 'GET' : 'POST', headers }, res => {
      const chunks = []
      res.on('data', d => chunks.push(d))
      res.on('end', () => resolve({ status: res.statusCode, text: Buffer.concat(chunks).toString() }))
    })
    req.on('error', reject)
    if (payload) req.write(payload)
    req.end()
  })
}
function openStream(body) {
  const payload = JSON.stringify(body)
  const headers = { authorization: 'Bearer ' + token(), 'content-type': 'application/json', 'content-length': Buffer.byteLength(payload) }
  let text = ''
  let done
  const ready = new Promise(resolve => { done = resolve })
  const req = http.request({ host: '127.0.0.1', port, path: '/v1/chat/completions', method: 'POST', headers }, res => {
    res.on('data', chunk => { text += chunk; done() })
    res.on('end', () => done())
  })
  req.on('error', () => done())
  req.write(payload)
  req.end()
  return {
    text: () => text,
    until: async (pred, ms = 12000) => {
      const start = Date.now()
      while (!pred(text) && Date.now() - start < ms) await new Promise(r => setTimeout(r, 50))
      return text
    },
    close: () => req.destroy(),
  }
}
function jobFiles() {
  return fs.readdirSync(jobsDir).filter(name => name.endsWith('.json')).map(name => JSON.parse(fs.readFileSync(path.join(jobsDir, name), 'utf8')))
}

try {
  for (let i = 0; i < 50; i++) {
    if (fs.existsSync(path.join(runtime, 'aime', 'api-token'))) {
      try { if ((await call('/api/status')).status === 200) break } catch { /* starting */ }
    }
    if (i === 49) throw new Error('the server did not start')
    await new Promise(r => setTimeout(r, 100))
  }
  const hello = await call('/v1/chat/completions', {
    model: 'aime-agent/auto', stream: false,
    messages: [{ role: 'user', content: 'Hello' }],
  })
  assert.equal(hello.status, 200, hello.text.slice(0, 300))
  const chat = seen.at(-1)
  assert.equal(chat.think, false)
  assert.equal(chat.keep_alive, '15m')
  assert.equal(chat.model, 'llama3.2:3b')
  assert.equal(chat.model.includes('qwen3.5'), false)

  const build = openStream({
    model: 'aime-agent/auto', stream: true,
    messages: [{ role: 'user', content: 'write a python file named hello.py' }],
  })
  const started = await build.until(text => text.includes('Starting in'))
  assert.match(started, /Starting job/)
  const jobs = jobFiles()
  assert.equal(jobs.length, 1)
  assert.match(jobs[0].task, /hello\.py/)
  const id8 = jobs[0].id.slice(0, 8)
  await new Promise(r => setTimeout(r, 200))
  const approved = openStream({
    model: 'aime-agent/auto', stream: true,
    messages: [{ role: 'user', content: 'do it' }],
  })
  const approval = await approved.until(text => text.includes(id8))
  assert.match(approval, new RegExp(id8))
  const running = await build.until(text => text.includes('Starting the job'), 8000)
  assert.match(running, /Starting the job/, 'do it approves the pending job')
  await call('/v1/chat/completions', { model: 'aime-agent/auto', stream: false, messages: [{ role: 'user', content: 'stop' }] })
  build.close(); approved.close()
  await new Promise(r => setTimeout(r, 300))

  const offer = openStream({
    model: 'aime-agent/auto', stream: true,
    messages: [
      { role: 'user', content: 'build a notes app in python' },
      { role: 'assistant', content: "I'll build that for you." },
      { role: 'user', content: 'do it' },
    ],
  })
  const offered = await offer.until(text => /Starting job/.test(text))
  assert.match(offered, /Starting job/)
  const again = jobFiles().find(job => /notes app/.test(job.task || ''))
  assert.ok(again, 'do it after a build offer writes a job for that offer')
  assert.match(offered, new RegExp(again.project))
  await call('/v1/chat/completions', { model: 'aime-agent/auto', stream: false, messages: [{ role: 'user', content: 'stop' }] })
  offer.close()
  console.log('aime chat checks passed')
} finally {
  child.kill('SIGTERM')
  ollama.close()
  await new Promise(r => setTimeout(r, 200))
}
