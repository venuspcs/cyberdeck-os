import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { formatPullLine, notePullLine, removalPlan } from '../src/discover.mjs'

assert.equal(formatPullLine({ status: 'pulling', completed: 25, total: 100 }), 'pulling 25%')
assert.equal(formatPullLine({ status: 'success' }), 'success')
assert.equal(formatPullLine({ error: 'no such model' }), 'error: no such model')
let state = { model: 'qwen', lines: [], done: false, error: '' }
state = notePullLine(state, '{"status":"pulling","completed":1,"total":2}')
assert.equal(state.lines.at(-1), 'pulling 50%')
state = notePullLine(state, { error: 'disk full' })
assert.equal(state.done, true)
assert.match(state.error, /disk full/)

const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'aime-rm-'))
const gguf = path.join(dir, 'demo.gguf')
fs.writeFileSync(gguf, 'x')
assert.equal(removalPlan('qwen3:4b', false, dir).ok, false)
assert.equal(removalPlan('qwen3:4b', true, dir).kind, 'ollama')
assert.equal(removalPlan(gguf, true, dir).kind, 'gguf')
assert.equal(removalPlan('/etc/passwd', true, dir).ok, false)
assert.equal(removalPlan(path.join(dir, '..', 'outside.gguf'), true, dir).ok, false)
console.log('PASS pull progress')
