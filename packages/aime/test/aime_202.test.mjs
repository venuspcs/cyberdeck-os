// AIME 2.0.2: write paths stay in the project, chat cannot claim runs, placeholder paths refused, multi-agent tools off.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import { fixWritePath, hintDeniedWrites, scrubFakeClaims, normalizeMessagePermissions } from '../src/toolfix.mjs'
import { unfilledPlaceholder } from '../src/commandpolicy.mjs'
import { dshPatchYaml, wrapTask, CHAT_SYSTEM } from '../src/dsh.mjs'
import { normalizeLlmPath } from '../src/llmbridge.mjs'

const dir = '/tmp/AIME-Projects/weather-gadget'
assert.equal(fixWritePath('write', { file_path: '/home/user/{app}/app.py', content: 'x' }, dir).file_path, 'app.py')
assert.equal(fixWritePath('write', { file_path: '/etc/passwd' }, dir).file_path, 'passwd')
assert.equal(fixWritePath('write', { file_path: dir + '/src/app.py' }, dir).file_path, dir + '/src/app.py')
assert.equal(fixWritePath('write', { file_path: 'src/app.py' }, dir).file_path, 'src/app.py')
assert.equal(fixWritePath('bash', { command: 'ls' }, dir).command, 'ls')
const m = normalizeMessagePermissions({ tool_calls: [{ function: { name: 'write', arguments: JSON.stringify({ file_path: '/home/user/{app}/app.py', content: '' }) } }] }, dir)
assert.equal(JSON.parse(m.tool_calls[0].function.arguments).file_path, 'app.py')
const hinted = hintDeniedWrites([{ role: 'tool', content: 'Error: permission denied: /home/user/{app}' }], dir)
assert.match(hinted[0].content, /weather-gadget/)
assert.equal(hintDeniedWrites([{ role: 'tool', content: 'ok' }], dir)[0].content, 'ok')

const s = scrubFakeClaims('Here is the plan.\n✅ Files revised: app.py\nRan python app.py\nThe forecast uses Open-Meteo.')
assert.equal(s.removed, 2); assert.doesNotMatch(s.text, /revised|Ran python/); assert.match(s.text, /Open-Meteo/)
assert.equal(scrubFakeClaims('Hello there.').removed, 0)
assert.match(CHAT_SYSTEM, /cannot run tools/)

assert.equal(unfilledPlaceholder('mkdir -p /home/user/{app}'), true)
assert.equal(unfilledPlaceholder('cd {project}'), true)
assert.equal(unfilledPlaceholder('echo ${HOME}/x'), false)
assert.equal(unfilledPlaceholder('mkdir -p src/{a,b}'), false)
assert.equal(unfilledPlaceholder("cat > app.py <<'EOF'\nprint(f'https://api/{city}')\nEOF"), false)

const y = dshPatchYaml({ name: 'p' }, { baseURL: 'http://127.0.0.1:1/llm/p/ollama/v1', providerId: 'ollama' }, 'qwen3:14b', {})
assert.match(y, /tool-subagent-control\n  disabled: true/); assert.match(y, /tool-agent-team\n  disabled: true/)
assert.match(wrapTask('make app', { dir, skills: [] }), /^PROJECT FOLDER: \/tmp\/AIME-Projects\/weather-gadget/)

assert.ok(normalizeLlmPath('/llm/Weather%20Gadget/peer:Desk/v1/chat/completions'))
assert.equal(normalizeLlmPath('/llm/x%2F/p/v1'), null)

const srv = fs.readFileSync(new URL('../src/server.mjs', import.meta.url), 'utf8')
assert.match(srv, /jobFromHistory\(b\.messages\)/); assert.match(srv, /realFileChanges\(job\)/); assert.match(srv, /scrub: scrubFakeClaims/)
const dsh = fs.readFileSync(new URL('../src/dsh.mjs', import.meta.url), 'utf8')
assert.match(dsh, /noProgressSec/); assert.match(dsh, /firstReplySec/); assert.match(dsh, /same error happened twice/)
console.log('PASS aime 2.0.2 (project paths, no fake runs, placeholders, multi-agent off, watchdogs)')
