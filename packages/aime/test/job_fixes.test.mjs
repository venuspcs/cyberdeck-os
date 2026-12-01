import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { spawnSync } from 'node:child_process'

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'aime-job-'))
process.env.AIME_DATA_DIR = path.join(tmp, 'data')
process.env.AIME_CONFIG_DIR = path.join(tmp, 'cfg')
process.env.AIME_TEST = '1'
process.env.AIME_FLATPAK = '1'
process.env.XDG_RUNTIME_DIR = path.join(tmp, 'run')
fs.mkdirSync(process.env.XDG_RUNTIME_DIR, { recursive: true })

const { commandBlocked } = await import('../src/commandpolicy.mjs')
const { isolatedEnv, runDsh, unparsedToolCall, expectsWrittenFile } = await import('../src/dsh.mjs')

assert.equal(commandBlocked('chmod 444 .', { readOnly: true }), 'metadata change')
assert.equal(commandBlocked('chown user file', { readOnly: true }), 'metadata change')
assert.equal(commandBlocked('chmod 444 .', { readOnly: false }), '')

const env = isolatedEnv({ skills: [] })
const note = path.join(tmp, 'note')
fs.writeFileSync(note, 'x', { mode: 0o644 })
const blocked = spawnSync(path.join(env.HOME, 'bin', 'chmod'), ['444', note], {
  env: { ...process.env, AIME_READ_ONLY: '1', PATH: env.PATH }, encoding: 'utf8',
})
assert.equal(blocked.status, 126, blocked.stderr)
assert.equal(fs.statSync(note).mode & 0o777, 0o644)

const project = path.join(tmp, 'proj')
fs.mkdirSync(path.join(project, '.aime'), { recursive: true })
const bin = path.join(tmp, 'noop')
fs.writeFileSync(bin, '#!/bin/sh\necho no\n', { mode: 0o755 })
const out = await runDsh(
  { dsh: { bin, profile: 'h', permissionMode: 'read-only' }, listen: { port: 9 } },
  { dir: project, name: 'p', skills: [] }, '/dev/null', 'x', () => {}, {}, null, {},
)
assert.equal(out.code, 127)
assert.match(out.final, /will not run the agent/)
assert.equal(fs.existsSync(path.join(project, '.aime', 'agent-env')), false)

assert.equal(unparsedToolCall('{"name":"bash","arguments":{"command":"ls","sandbox_permissions":"nope"}}'), true)
assert.equal(unparsedToolCall('{"name":"bash","parameters":{"command":"ls"}}'), true)
assert.equal(unparsedToolCall('{"name":"bash","args":{"command":"uname"}}'), true)
assert.equal(unparsedToolCall('{"name":"shell","input":{"command":"id"}}'), true)
assert.equal(unparsedToolCall('wrote probe-results.txt'), false)
assert.equal(expectsWrittenFile('run uname and read /etc/os-release'), false)
assert.equal(expectsWrittenFile('list the files and cat README'), false)
assert.equal(expectsWrittenFile('Write probe-results.txt'), true)
console.log('PASS job fixes')
