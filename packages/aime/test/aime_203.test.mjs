// AIME 2.0.3: verification of finished work, resident models pass the memory guard, real fallback, placeholder cleanup.
import assert from 'node:assert/strict'
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'
import { checkProject, ranProgram, conkySyntaxOk, isConkyConfig } from '../src/verify.mjs'

const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'aime203-'))
fs.writeFileSync(path.join(dir, 'weather.py'), 'print("25°C, Clear")\n')
fs.writeFileSync(path.join(dir, 'conky.conf'), 'TEXT\n${exec python3 weather.py}\n')
let p = checkProject({ dir, task: 'make a weather gadget for conky that shows the current weather', files: ['weather.py', 'conky.conf'] })
assert.ok(p.some(x => /hardcoded/.test(x)), 'stub weather flagged')
assert.ok(p.some(x => /Conky syntax/.test(x)), 'old conky syntax flagged')
fs.writeFileSync(path.join(dir, 'weather.py'), 'import urllib.request, json\nr = json.load(urllib.request.urlopen("https://api.open-meteo.com/v1/forecast?latitude=30&longitude=-87&current=temperature_2m"))\nprint(f"{r[\'current\'][\'temperature_2m\']}°C")\n')
fs.writeFileSync(path.join(dir, 'conky.conf'), 'conky.config = { update_interval = 600 }\nconky.text = [[${execi 600 python3 weather.py}]]\n')
p = checkProject({ dir, task: 'make a weather gadget for conky that shows the current weather', files: ['weather.py', 'conky.conf'] })
assert.deepEqual(p, [], 'real version passes')
fs.writeFileSync(path.join(dir, 'app.py'), 'API = "YOUR_API_KEY"\n')
assert.ok(checkProject({ dir, task: 'hello', files: ['app.py'] }).some(x => /placeholder/.test(x)))
assert.equal(conkySyntaxOk('conky.config = {}\nconky.text = [[x]]'), true)
assert.equal(isConkyConfig('.conkyrc'), true); assert.equal(isConkyConfig('src/app.py'), false)
assert.equal(ranProgram([{ command: 'python3 weather.py', ok: true }], [dir + '/weather.py']), true)
assert.equal(ranProgram([{ command: 'cat weather.py', ok: true }], ['weather.py']), false)
assert.equal(ranProgram([{ command: 'python3 weather.py', ok: false }], ['weather.py']), false)
assert.equal(ranProgram([], ['notes.md']), true)
fs.rmSync(dir, { recursive: true, force: true })

const srv = fs.readFileSync(new URL('../src/server.mjs', import.meta.url), 'utf8')
assert.match(srv, /if \(await isResident\(bare\)\) return \{ ok: true, resident: true \}/, 'guard passes resident models')
assert.match(srv, /!\(await isResident\(m\.model\)\)/, 'mid-job re-check skips the loaded model')
assert.match(srv, /falling back to/, 'real fallback')
assert.match(srv, /cleanPlaceholderFolders\(cfg\.projectsRoot\)/, 'placeholder cleanup on start')
assert.match(srv, /keep_alive: '30m'/, 'same keep_alive every step')
assert.match(srv, /small model \(4B or less\)/)
// residentIn logic (copied shape)
const residentSrc = srv.match(/function residentIn\(loaded, model\) \{[\s\S]*?\n\}/)[0]
const residentIn = new Function('return ' + residentSrc)()
assert.equal(residentIn([{ name: 'qwen3-aime:8b' }], 'qwen3:8b'), true)
assert.equal(residentIn([{ name: 'qwen3-aime:8b' }], 'ollama/qwen3-aime:8b'), true)
assert.equal(residentIn([{ name: 'llama3.2:3b' }], 'qwen3:8b'), false)
// network-only failures are a warning, not a failure
import { runStatus, isNetworkError } from '../src/verify.mjs'
for (const out of ['socket.gaierror: [Errno -3] Temporary failure in name resolution', 'requests.exceptions.ConnectionError: HTTPSConnectionPool(host=api.open-meteo.com): Max retries exceeded', 'urllib.error.URLError: <urlopen error [Errno 101] Network is unreachable>', 'TypeError: fetch failed (cause: getaddrinfo ENOTFOUND api.example.com)', 'curl: (6) Could not resolve host: wttr.in', 'connect ECONNREFUSED 1.2.3.4:443', 'requests.exceptions.ReadTimeout: read timed out'])
  assert.equal(isNetworkError(out), true, out)
for (const out of ['NameError: name x is not defined', 'SyntaxError: invalid syntax', 'KeyError: temperature']) assert.equal(isNetworkError(out), false, out)
assert.equal(runStatus([{ command: 'python3 weather.py', ok: false, netErr: true }], ['weather.py']), 'network')
assert.equal(runStatus([{ command: 'python3 weather.py', ok: false, netErr: false }], ['weather.py']), 'none')
assert.equal(runStatus([{ command: 'python3 weather.py', ok: false, netErr: true }, { command: 'python3 weather.py', ok: true }], ['weather.py']), 'ran')
assert.equal(runStatus([], ['weather.py']), 'none')
assert.match(srv, /rs === 'network'/, 'server treats network-only failures as a warning')
assert.match(srv, /netErr: !ok && isNetworkError\(res\)/)
// a real fetching script with no network is not flagged as a stub; a hardcoded one still is
console.log('PASS aime 2.0.3 (verification, resident guard, fallback, placeholder cleanup)')
