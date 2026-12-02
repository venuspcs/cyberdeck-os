import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'

const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'aime-disc-'))
process.env.AIME_DATA_DIR = path.join(dir, 'data')
process.env.AIME_CONFIG_DIR = path.join(dir, 'cfg')
process.env.AIME_CATALOG_OFFLINE = '1'
fs.mkdirSync(process.env.AIME_DATA_DIR, { recursive: true })
fs.writeFileSync(path.join(process.env.AIME_DATA_DIR, 'catalog-online.json'), JSON.stringify({
  fetchedAt: Date.now(),
  models: [{ name: 'qwen2.5-coder', tags: ['code', 'tools'], sizes: [['7b', 7.6, 4.7]], source: 'online', quant: 'Q4_K_M', license: 'Apache-2.0' }],
}))

const { rowsFromCatalog, parseHfModels, quantFromFilename, pullAllowed } = await import('../src/discover.mjs')
const { searchLibrary } = await import('../src/catalog.mjs')
const { clientUidFromProc } = await import('../src/guard.mjs')

assert.equal(quantFromFilename('demo-Q4_K_M.gguf'), 'Q4_K_M')
assert.equal(quantFromFilename('demo.Q5_K_S.gguf'), 'Q5_K_S')
const hf = parseHfModels([{
  id: 'org/Demo-Coder', pipeline_tag: 'text-generation', usedStorage: 5e9,
  cardData: { license: 'apache-2.0' }, siblings: [{ rfilename: 'demo-Q5_K_M.gguf' }],
}])
assert.equal(hf.length, 1)
assert.equal(hf[0].quant, 'Q5_K_M')
assert.equal(hf[0].license, 'apache-2.0')
assert.equal(hf[0].source, 'huggingface')
assert.equal(parseHfModels([{ id: 'org/not-gguf', siblings: [{ rfilename: 'readme.md' }] }]).length, 0)

const offline = await searchLibrary('coder')
assert.equal(offline.online, false)
assert.equal(offline.models[0].name, 'qwen2.5-coder')
const rows = rowsFromCatalog(offline.models, {
  query: 'coder', task: 'code', onlyFit: true,
  nodeMem: { ramAvailGB: 64, vramFreeGB: 16, vramTotalGB: 16, reclaimGB: 0 },
  rc: { marginGB: 3, kvGB: 1.5 },
})
assert.equal(rows.length, 1)
assert.equal(rows[0].model, 'qwen2.5-coder:7b')
assert.equal(rows[0].quant, 'Q4_K_M')
assert.equal(rows[0].license, 'Apache-2.0')
assert.equal(rows[0].fit, true)
const tooBig = rowsFromCatalog(offline.models, {
  query: 'coder', task: 'code', onlyFit: true,
  nodeMem: { ramAvailGB: 2, vramFreeGB: 0, reclaimGB: 0 },
  rc: { marginGB: 3, kvGB: 1.5 },
})
assert.equal(tooBig.length, 0)
assert.equal(pullAllowed('hf.co/org/Demo', false), false)
assert.equal(pullAllowed('hf.co/org/Demo', true), true)

const tcp = [
  '  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode',
  '   0: 0100007F:C3A1 0100007F:223D 01 00000000:00000000 00:00000000 00000000  1000        0 10 1 0000000000000000 20 4 30 10 -1',
  '   1: 0100007F:223D 0100007F:C3A1 01 00000000:00000000 00:00000000 00000000     0        0 11 1 0000000000000000 20 4 30 10 -1',
].join('\n')
assert.equal(clientUidFromProc(tcp, 0xC3A1, 0x223D), 1000)
assert.equal(clientUidFromProc(tcp, 0x223D, 0xC3A1), 0)

const page = fs.readFileSync(new URL('../desktop/local_ai/page.py', import.meta.url), 'utf8')
const pull = page.slice(page.indexOf('def pull_selected_model'))
assert.ok(pull.indexOf('question') !== -1 && pull.indexOf('question') < pull.indexOf("'confirm': True"))
assert.match(fs.readFileSync(new URL('../src/server.mjs', import.meta.url), 'utf8'), /pullAllowed\(name, b\.confirm === true\)/)

console.log('PASS discover 1.0.5')
