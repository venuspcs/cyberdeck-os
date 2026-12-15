// AIME 2.8.5 fix1: several add-ons download one after another; map viewer size is shown.
import assert from 'node:assert/strict'
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'
import { fileURLToPath } from 'node:url'
import * as ADD from '../src/addons.mjs'
const HERE = path.dirname(fileURLToPath(import.meta.url))
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'aime285f1-'))
const until = async (fn, ms = 60000) => { const t = Date.now(); while (Date.now() - t < ms) { if (await fn()) return true; await new Promise(r => setTimeout(r, 30)) } return false }
// unpkg-style server: no Content-Length on HEAD or GET
const mk = (n, slow = false) => async (u, o = {}) => ({ ok: true, status: 200, headers: new Map(), body: (async function* () { const b = Buffer.alloc(1000, 7); for (let i = 0; i < n; i++) { if (o.signal?.aborted) throw new Error('aborted'); if (slow) await new Promise(r => setTimeout(r, 60)); yield b } })() })
const sized = mk(10)
{ const l = await ADD.list(tmp, { fetchImpl: sized }); const mv = l.addons.find(a => a.id === 'map-viewer'); assert.equal(mv.size, 30000, 'map viewer size counted even without Content-Length') }
const plan = await ADD.planMany(tmp, ['map-viewer', 'kiwix-tools', 'nope'], { fetchImpl: sized }); assert.deepEqual(plan.items.map(x => x.id), ['map-viewer', 'kiwix-tools']); assert.equal(plan.total, 40000); assert.equal(plan.tooBig, false)
// too big against the total
assert.equal(ADD.tooBig(1.2e9 + 0.5e9, 1.5e9), true); assert.equal(ADD.tooBig(0.6e9 + 0.5e9, 1.5e9), false)   // the total of several is what gets checked
// queue: two run one after another
const slow = mk(20, true)
const added = ADD.enqueueMany(tmp, ['map-viewer', 'sd-model'], { fetchImpl: slow }); assert.deepEqual(added, ['map-viewer', 'sd-model'])
assert.equal(ADD.jobs.get('sd-model').queued, true, 'second waits in line')
await new Promise(r => setTimeout(r, 200)); assert.equal(ADD.jobs.get('sd-model').got, 0, 'second has not started while the first runs')
assert.ok(await until(() => ADD.installed(tmp, 'map-viewer') && ADD.installed(tmp, 'sd-model')), 'both installed')
// cancel the one waiting in line, and cancel all
{ const a2 = ADD.enqueueMany(tmp, ['pmtiles', 'sd-engine'], { fetchImpl: slow }); await new Promise(r => setTimeout(r, 150))
  assert.equal(ADD.cancel('sd-engine'), true); assert.equal(ADD.jobs.get('sd-engine').error, 'cancelled')
  assert.equal(ADD.cancel('pmtiles'), true); assert.ok(await until(() => ADD.jobs.get('pmtiles').error === 'cancelled'))
  assert.ok(!fs.existsSync(path.join(tmp, 'pmtiles.part'))); assert.ok(!ADD.installed(tmp, 'sd-engine')) }
{ ADD.enqueueMany(tmp, ['pmtiles', 'sd-engine', 'kiwix-tools'], { fetchImpl: slow }); await new Promise(r => setTimeout(r, 150)); assert.ok(ADD.cancelAll() >= 2); assert.ok(await until(() => ['pmtiles', 'sd-engine', 'kiwix-tools'].every(i => ADD.jobs.get(i).error === 'cancelled'))) }
const srv = fs.readFileSync(path.join(HERE, '../src/server.mjs'), 'utf8'); for (const r of ["'/api/addons/plan'", "'/api/addons/download-many'", 'b.all === true']) assert.ok(srv.includes(r), r)
fs.rmSync(tmp, { recursive: true, force: true }); console.log('aime_285 fix1 ok')
