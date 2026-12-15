import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'

const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'aime-107-'))
process.env.AIME_DATA_DIR = path.join(dir, 'data')
process.env.AIME_CONFIG_DIR = path.join(dir, 'cfg')
fs.mkdirSync(process.env.AIME_DATA_DIR, { recursive: true })

const { rowsFromCatalog, discoverResult } = await import('../src/discover.mjs')
const { readMemoryNotes, withMemory, memoryPath } = await import('../src/memory.mjs')
const { formatLocal, formatDuration } = await import('../src/localtime.mjs')
const { isRebuildRequest, rebuildTask, REBUILD_MARK } = await import('../src/rebuild.mjs')
const { isConversational, wrapTask } = await import('../src/dsh.mjs')
const { auditLine } = await import('../src/rootqueue.mjs')
const { classify } = await import('../src/models.mjs')

const popular = [
  { name: 'molmo3', tags: ['tools', 'vision', 'chat'], sizes: [['7b', 7, 5]], source: 'online', license: 'see the model card' },
  { name: 'autotrust', tags: ['tools', 'chat'], sizes: [['8b', 8, 6]], source: 'online', license: 'see the model card' },
  { name: 'mimo', tags: ['tools', 'chat'], sizes: [['7b', 7, 5]], source: 'online', license: 'see the model card' },
  { name: 'bonsai', tags: ['tools', 'chat'], sizes: [['3b', 3, 2]], source: 'online', license: 'see the model card' },
  { name: 'qwen2.5-coder', tags: ['code', 'tools', 'chat'], sizes: [['7b', 7.6, 4.7]], source: 'online', quant: 'Q4_K_M', license: 'Apache-2.0' },
]
const names = rows => rows.map(row => row.model)

const code = rowsFromCatalog(popular, { task: 'code' })
assert.deepEqual(names(code), ['qwen2.5-coder:7b'], 'code keeps the coder and drops tools-only models')
const again = rowsFromCatalog(popular, { query: 'bonsai', task: 'chat' })
assert.deepEqual(names(again), ['bonsai:3b'], 'a second search with a new query is a new result')
const sized = rowsFromCatalog(popular, { task: 'chat', maxGB: 3 })
assert.deepEqual(names(sized), ['bonsai:3b'], 'the size filter drops larger models')
const tight = rowsFromCatalog(popular, {
  task: 'code', onlyFit: true,
  nodeMem: { ramAvailGB: 6, vramFreeGB: 0, reclaimGB: 0 },
  rc: { marginGB: 3, kvGB: 1.5 },
})
assert.equal(tight.length, 0, 'a coder that does not fit is hidden when the fit filter is on')
const loose = rowsFromCatalog(popular, {
  task: 'chat', onlyFit: true,
  nodeMem: { ramAvailGB: 32, vramFreeGB: 0, reclaimGB: 0 },
  rc: { marginGB: 3, kvGB: 1.5 },
})
assert.ok(loose.some(row => row.model === 'bonsai:3b') && loose.every(row => row.fit), 'fit and category both apply')
const counted = discoverResult(popular, { task: 'code' })
assert.equal(counted.count, 1)
assert.equal(counted.rows.length, 1)

const file = memoryPath()
fs.writeFileSync(file, 'Lives in a blue notebook.\n')
assert.match(readMemoryNotes(), /blue notebook/)
const system = withMemory('You are AIME.', readMemoryNotes())
assert.match(system, /blue notebook/)
assert.match(system, /You are AIME/)
fs.writeFileSync(file, '   \n')
assert.equal(readMemoryNotes(), '')
assert.equal(withMemory('You are AIME.', readMemoryNotes()), 'You are AIME.')
fs.rmSync(file)
assert.equal(readMemoryNotes(), '')
const task = wrapTask('tell me about myself', { skills: [] })
assert.doesNotMatch(task, /blue notebook/)
fs.writeFileSync(file, 'Prefers short answers.')
assert.match(wrapTask('fix the tests', { skills: [] }), /Prefers short answers/)
fs.rmSync(file)
assert.doesNotMatch(wrapTask('fix the tests', { skills: [] }), /Prefers short answers/)

assert.equal(isConversational('tell me about myself'), true)
assert.equal(isConversational('rebuild the website from this spec'), false)
assert.equal(isRebuildRequest('rebuild the app from the screenshot'), true)
assert.equal(classify('rebuild the website from this spec', false).hard, true)
const brief = rebuildTask({ request: 'match the layout', spec: 'A page with one button.', screenshot: 'A blue header.' })
assert.ok(brief.startsWith(REBUILD_MARK))
assert.match(brief, /one button/)
assert.match(brief, /blue header/)
assert.equal(isConversational(brief), false)

const local = formatLocal(Date.UTC(2026, 11, 4, 16, 28, 0), 'America/Los_Angeles')
assert.match(local, /2026-12-04 08:28:00/)
assert.match(local, /PST|GMT-8|Pacific/)
assert.doesNotMatch(local, /Z$/)
assert.equal(formatDuration(0, 90_000), '')
assert.equal(formatDuration(1_000, 91_000), '1m 30s')
const audit = auditLine({ source: 'user', feature: 'log', action: 'check', why: 'test', outcome: 'ok', when: Date.UTC(2026, 11, 4, 16, 28, 0) })
assert.doesNotMatch(audit, /T16:28:00Z/)
assert.match(audit, /source="user"/)

const server = fs.readFileSync(new URL('../src/server.mjs', import.meta.url), 'utf8')
assert.match(server, /withMemory\(CHAT_SYSTEM, notes\)/)
assert.match(server, /withMemory\(voiceSystem\(\), notes\)/)
assert.match(server, /version: '2\.8\.[1234567]'/)
assert.match(server, /maxgb/)

console.log('PASS aime 1.0.7')
