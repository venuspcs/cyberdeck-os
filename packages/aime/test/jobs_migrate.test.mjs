import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { jobsDir, legacyJobsDir } from '../src/jobsdir.mjs'

const root = fs.mkdtempSync(path.join(os.tmpdir(), 'aime-jobs-'))
const home = path.join(root, 'home')
const data = path.join(root, 'data')
const legacy = legacyJobsDir(home)
fs.mkdirSync(legacy, { recursive: true })
fs.writeFileSync(path.join(legacy, 'job9.json'), JSON.stringify({ id: 'job9', task: 'still here' }))
const dest = jobsDir(data, home)
const copied = JSON.parse(fs.readFileSync(path.join(dest, 'job9.json'), 'utf8'))
assert.equal(copied.task, 'still here')
fs.writeFileSync(path.join(dest, 'job9.json'), JSON.stringify({ id: 'job9', task: 'kept' }))
jobsDir(data, home)
assert.equal(JSON.parse(fs.readFileSync(path.join(dest, 'job9.json'), 'utf8')).task, 'kept')
const same = jobsDir(path.join(home, '.local', 'share', 'aime'), home)
assert.equal(path.resolve(same), path.resolve(legacy))
console.log('PASS jobs migrate')
