import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { appendAudit, splitRootRequests, ROOT_TTL_MS } from '../src/rootqueue.mjs'

const now = Date.now()
const stale = { id: 'abc', job: '1d4f9d81', command: 'sudo apt install rg', status: 'pending', requested: now - ROOT_TTL_MS - 1000 }
const fresh = { id: 'def', job: '1d4f9d81', command: 'sudo apt install rg', status: 'pending', requested: now }
const split = splitRootRequests([stale, fresh], now)
assert.deepEqual(split.pending.map(r => r.id), ['def'])
assert.deepEqual(split.expired.map(r => r.id), ['abc'])

const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'aime-audit-'))
appendAudit(dir, {
  source: 'agent', feature: 'Agent job 1d4f9d81', action: stale.command,
  why: 'The request expired before you opened the queue.', outcome: 'expired', when: now,
})
const text = fs.readFileSync(path.join(dir, 'audit.log'), 'utf8')
assert.match(text, /source="agent"/)
assert.match(text, /action="sudo apt install rg"/)
assert.match(text, /outcome="expired"/)
assert.equal(fs.statSync(path.join(dir, 'audit.log')).mode & 0o777, 0o600)
console.log('PASS root queue')
