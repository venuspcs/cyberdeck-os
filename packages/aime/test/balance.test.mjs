import assert from 'node:assert/strict'
import { capabilityScore, machineFits, planWork, fallbackToLocal } from '../src/balance.mjs'
import { fits, vramHolds } from '../src/models.mjs'
import { asModel, handoffModel } from '../src/config.mjs'
import { loadDecision } from '../src/models.mjs'
import { Router } from '../src/router.mjs'

const rig = { name: 'desktop', gpuKind: 'nvidia', gpuName: 'RTX 3060 Ti', vramFreeGB: 8, ramFreeGB: 32, swap: true, cpuThreads: 16, tokensPerSec: 80, load: 0.1, busy: false, local: false }
const laptop = { name: 'laptop', gpuKind: 'apu', gttFreeGB: 4, vramFreeGB: 0, ramFreeGB: 23, swap: false, zram: false, cpuThreads: 16, tokensPerSec: 15, load: 0.2, busy: false, local: true }
assert.ok(capabilityScore(rig) > capabilityScore(laptop), 'the 8 GB desktop outranks the APU laptop')

const plan = planWork('Implement the settings page and write the code that saves it.', [rig, laptop])
const by = Object.fromEntries(plan.steps.map(s => [s.kind, s]))
assert.equal(by.plan.node, 'desktop', by.plan.why)
assert.equal(by.code.node, 'desktop', by.code.why)
assert.equal(by.test.node, 'laptop', by.test.why)
assert.notEqual(by.summary.node, 'laptop', 'a capped machine keeps one model, so the summary is not a second load')
assert.match(plan.lines.join('\n'), /desktop/)
assert.match(plan.assignment, /desktop: code/)
assert.match(plan.assignment, /laptop: test/)

const cpu = { name: 'cpu', gpuKind: 'none', ramFreeGB: 64, swap: false, local: true, cpuThreads: 8 }
assert.equal(machineFits(cpu, { paramsB: 8, sizeGB: 5, context: 16000 }).ok, false)
assert.equal(machineFits(cpu, { paramsB: 3, sizeGB: 2, context: 4000 }).ok, true)
const heavy = planWork('Implement a large feature and write the code.', [cpu, rig])
assert.equal(heavy.steps.find(s => s.kind === 'code').node, 'desktop')

// An 8 GB card can hold the code model, but not that model plus the plan
// model at the same time. Those steps run one after the other, so both
// stay on the higher score. The light step spills to the weaker machine.
const strong = { name: 'desktop', gpuKind: 'nvidia', vramFreeGB: 6, vramTotalGB: 8, ramFreeGB: 16, swap: true, cpuThreads: 16, tokensPerSec: 80, load: 0, busy: false, local: false }
const weak = { name: 'laptop', gpuKind: 'amd', vramFreeGB: 1, vramTotalGB: 2, ramFreeGB: 20, swap: false, cpuThreads: 8, tokensPerSec: 12, load: 0, busy: false, local: true }
assert.ok(capabilityScore(strong) > capabilityScore(weak), 'the discrete GPU outranks the smaller machine')
const ordered = planWork('Implement the settings page and write the code that saves it.', [weak, strong])
const where = Object.fromEntries(ordered.steps.map(s => [s.kind, s.node]))
assert.equal(where.plan, 'desktop', ordered.steps.find(s => s.kind === 'plan').why)
assert.equal(where.code, 'desktop', ordered.steps.find(s => s.kind === 'code').why)
assert.equal(where.test, 'laptop', ordered.steps.find(s => s.kind === 'test').why)

// Scores in the same range as the retest: the higher card is about 800,
// the other machine about 690, and the 8 GB card cannot hold the plan
// model and the code model together. The code step still stays on the
// higher score because those steps do not run at the same time.
const scoredRig = { name: 'desktop', gpuKind: 'nvidia', vramFreeGB: 7.4, vramTotalGB: 8, ramFreeGB: 12, swap: true, cpuThreads: 8, tokensPerSec: 35, load: 0.1, busy: false, local: false, powerLimitW: 200 }
const scoredOther = { name: 'laptop', gpuKind: 'amd', vramFreeGB: 6.4, vramTotalGB: 8, ramFreeGB: 18, swap: false, cpuThreads: 16, tokensPerSec: 20, load: 0.4, busy: false, local: true }
const rigScore = capabilityScore(scoredRig)
const otherScore = capabilityScore(scoredOther)
assert.ok(rigScore > 800 && rigScore < 820, `higher score ${rigScore}`)
assert.ok(otherScore > 680 && otherScore < 710, `lower score ${otherScore}`)
assert.equal(vramHolds(8, [5, 5], 2).ok, false)
const scored = planWork('Implement the settings page and write the code that saves it.', [scoredOther, scoredRig])
assert.equal(scored.steps.find(s => s.kind === 'code').node, 'desktop', scored.steps.find(s => s.kind === 'code').why)
assert.equal(scored.steps.find(s => s.kind === 'test').node, 'laptop')

const moved = fallbackToLocal(by.code, [rig, laptop])
assert.equal(moved.node, 'laptop')
assert.match(moved.why, /timed out/)

assert.deepEqual(asModel('qwen3:8b'), { provider: 'ollama', model: 'qwen3:8b' })
assert.deepEqual(asModel({ provider: 'ollama', model: 'qwen3:8b' }), { provider: 'ollama', model: 'qwen3:8b' })
assert.deepEqual(handoffModel({ provider: 'ollama', model: 'qwen3:8b' }, 'desktop'), { provider: 'peer:desktop', model: 'qwen3:8b' })
assert.deepEqual(handoffModel({ provider: 'peer:laptop', model: 'qwen3:8b' }, 'desktop'), { provider: 'peer:laptop', model: 'qwen3:8b' })

const refused = loadDecision({ model: 'qwen3:8b', sizeGB: 5, paramsB: 8, mem: { gpuKind: 'none', ramAvailGB: 20, vramFreeGB: 0 }, loaded: [], swap: { present: false } })
assert.equal(refused.ok, false)
assert.match(refused.why, /4B/)
const okSmall = loadDecision({ model: 'llama3.2:3b', sizeGB: 2, paramsB: 3, mem: { gpuKind: 'none', ramAvailGB: 20, vramFreeGB: 0 }, loaded: [{ name: 'other', sizeGB: 4 }], swap: { present: false } })
assert.equal(okSmall.ok, true)
assert.deepEqual(okSmall.unload, ['other'])

const router = new Router(
  { apiKey: '', peers: { allow: [] }, defaultModel: { provider: 'ollama', model: 'x' } },
  { get: () => ({ url: `https://${['10', '0', '0', '8'].join('.')}:8766`, defaultProvider: 'ollama' }) },
)
const ep = router.endpoint('peer:desktop')
assert.equal(ep.viaPeer, true)
await assert.rejects(() => router.transportFor(ep)(ep.baseURL + '/chat/completions', {}, { model: 'ollama/qwen3:8b' }), /pairing key/)
assert.equal(router.transportFor({ viaPeer: false }), null)
const card = { ramAvailGB: 32, vramFreeGB: 3, vramTotalGB: 8, vramHeldGB: 5, gpuKind: 'nvidia' }
const beside = fits({ sizeGB: 4.7, nodeMem: card }, { marginGB: 2 })
assert.equal(beside.ok, false, beside.why)
assert.match(beside.why, /GPU/)
assert.equal(vramHolds(8, [5, 4.7], 2).ok, false)
assert.equal(machineFits({ ...rig, vramTotalGB: 8, vramFreeGB: 3 }, { sizeGB: 4.7, paramsB: 8, context: 8000 }, 5).ok, false)
console.log('PASS balance')
