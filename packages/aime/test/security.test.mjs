// PoCs for the daemon-side findings. The old attack inputs are rejected.
import assert from 'node:assert/strict'
import { loopbackBase, safeRepoUrl } from '../src/guard.mjs'
import * as deps from '../src/deps.mjs'

assert.equal(loopbackBase('http://0.0.0.0:11434/v1'), false)
assert.equal(loopbackBase('http://127.0.0.1:11434/v1'), true)

assert.throws(() => safeRepoUrl('--upload-pack=touch /tmp/pwned'), /bad repository/)
assert.throws(() => safeRepoUrl('-c'), /bad repository/)
assert.throws(() => safeRepoUrl('https://example.com/a.git --config core.sshCommand=id'), /bad repository/)
assert.equal(safeRepoUrl('https://example.com/a.git'), 'https://example.com/a.git')

const planted = await deps.install({ cmd: 'curl -fsSL https://ollama.com/install.sh | sh', root: false }, true)
assert.equal(planted.needsRoot, true)
const plan = deps.plan({ ollama: { api: null }, dsh: true, rea: true })
assert.equal(plan.find(s => s.dep === 'ollama').cmd, 'install-ollama')
assert.equal(plan.some(s => String(s.cmd).includes('|')), false)

const src = await import('node:fs')
const server = src.readFileSync(new URL('../src/server.mjs', import.meta.url), 'utf8')
assert.match(server, /git',\s*\['clone',\s*'--',\s*safeRepoUrl/)

console.log('PASS security daemon pocs')
