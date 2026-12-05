import assert from 'node:assert/strict'; import { profile, choose, classify, fits, describe, primaryForCodeStep, retargetPrimaryLine, paramsB, beginGeneration, endGeneration, generationInFlight, unloadOthers } from '../src/models.mjs'
const mem = (ram, vram = 0, reclaim = 0) => ({ ramAvailGB: ram, vramFreeGB: vram, reclaimGB: reclaim })
const mk = (model, sizeGB, params, nodeMem, node = 'laptop', remote = false, provider = 'ollama') => ({ provider: remote ? `peer:${node}` : provider, model, node, sizeGB, remote, nodeMem, ...profile({ model, params: params + 'B', size: sizeGB * 1e9, capabilities: ['completion', 'tools'] }) })
const cd = mem(10), rig = mem(24, 8)
const C = [mk('llama3.2:3b', 2, 3.2, cd), mk('qwen2.5-coder:7b', 4.7, 7.6, cd), mk('gpt-oss:20b', 13.9, 20, cd),
           mk('qwen3-coder:30b', 19, 30, rig, 'rig', true), mk('devstral-small-2:24b', 15, 24, rig, 'rig', true)]
// tagging
assert.ok(profile({ model: 'qwen2.5-coder:7b', params: '7.6B' }).caps.code); assert.ok(profile({ model: 'gpt-oss:20b', params: '20B' }).caps.reason)
assert.ok(profile({ model: 'qwen3-coder:30b', params: '30B' }).strength > profile({ model: 'qwen2.5-coder:7b', params: '7.6B' }).strength)
assert.equal(paramsB({ params: '7.6B', model: 'qwen2.5-coder:7b' }), 7.6)
assert.equal(paramsB({ params: '20B', model: 'gpt-oss:20b' }), 20)
assert.equal(paramsB({ params: '800M', model: 'qwen3.5:0.8b' }), 0.8)
assert.ok(profile({ model: 'qwen3.5:0.8b', params: '800M' }).strength < 5, profile({ model: 'qwen3.5:0.8b', params: '800M' }).strength)
assert.equal(profile({ model: 'qwen3.5:2b', params: '2B' }).caps.reason, true)
const chatPool = [...C, mk('qwen3.5:2b', 1.5, 2, cd)]
let d = choose(chatPool, classify('hi', true)); assert.equal(d.pick.model, 'llama3.2:3b')
assert.equal(d.pick.caps.reason, false)
const onlyReason = [mk('qwen3.5:2b', 1.5, 2, cd)]
assert.equal(choose(onlyReason, classify('Hello', true)).pick, null)
beginGeneration('qwen3.5:2b')
assert.equal(generationInFlight('qwen3.5:2b:latest'), true)
const unloaded = []
const savedFetch = global.fetch
global.fetch = async (url, opts) => {
  if (String(url).endsWith('/api/ps')) return { json: async () => ({ models: [{ name: 'qwen3.5:2b', size: 2e9 }, { name: 'other:1b', size: 1e9 }] }) }
  unloaded.push(JSON.parse(opts.body).model)
  return { ok: true }
}
assert.deepEqual(await unloadOthers('http://127.0.0.1:9', 'llama3.2:3b'), ['other:1b'])
endGeneration('qwen3.5:2b')
assert.deepEqual(await unloadOthers('http://127.0.0.1:9', 'llama3.2:3b'), ['qwen3.5:2b', 'other:1b'])
global.fetch = savedFetch
// conversation -> smallest decent chat model
d = choose(C, classify('hi', true)); assert.equal(d.pick.model, 'llama3.2:3b')
// normal coding with only this machine's 10 GB: gpt-oss 20B (needs 16.8+3 > 10) is gated out, 7B coder wins
d = choose(C.filter(c => !c.remote), classify('add a --verbose flag to cli.py', false)); assert.equal(d.pick.model, 'qwen2.5-coder:7b'); assert.ok(d.skipped.some(s => s.c.model === 'gpt-oss:20b'))
// hard coding with the rig online: strongest fitting model (30B on rig: needs 22.4 GB; rig has 24 + 3 margin -> 27.4 > 24, so VRAM no, RAM no => gated)
d = choose(C, classify('refactor the whole project into modules', false)); assert.ok(d.pick); assert.ok(['devstral-small-2:24b'].includes(d.pick.model) || d.pick.model === 'qwen2.5-coder:7b', d.pick.model)
// plenty of RAM on the rig: hard task goes to the 30B coder and escalation list is empty
const rig2 = mem(40, 8); const C2 = [mk('qwen2.5-coder:7b', 4.7, 7.6, cd), mk('qwen3-coder:30b', 19, 30, rig2, 'rig', true)]
d = choose(C2, classify('clone this website from scratch', false)); assert.equal(d.pick.model, 'qwen3-coder:30b'); assert.equal(d.stronger.length, 0)
// normal task picks the 7B and offers the 30B as escalation
d = choose(C2, classify('fix the typo in README', false)); assert.equal(d.pick.model, 'qwen2.5-coder:7b'); assert.equal(d.stronger[0].model, 'qwen3-coder:30b')
// maxParams-style gating: nothing fits at all
d = choose([mk('qwen3-coder:30b', 19, 30, mem(5))], classify('fix a bug', false)); assert.equal(d.pick, null)
// loaded models count as reclaimable (they get unloaded first)
assert.ok(fits(mk('gpt-oss:20b', 13.9, 20, mem(2, 0, 20)), {}).ok); assert.ok(!fits(mk('gpt-oss:20b', 13.9, 20, mem(2, 0, 0)), {}).ok)
assert.match(describe(choose(C2, classify('fix the typo', false)), classify('fix the typo', false)), /Router picked/)

// A smaller copy of the same coder on the other machine used to become the primary
// even when the heavy code step stays on this machine.
const task = 'Implement a tiny Python module mul.py with mul(a, b) that returns a*b, plus tests. Write the files and run the tests.'
const localMem = mem(12, 7.4)
const peerMem = mem(18, 6.4)
const localCoder = mk('qwen2.5-coder:7b', 4.7, 7.6, localMem, 'desktop', false)
const peerCoder = mk('qwen2.5-coder:7b', 4.4, 7.6, peerMem, 'laptop', true)
const picked = choose([localCoder, peerCoder], classify(task, false))
assert.equal(picked.pick.node, 'laptop')
const chain = [{ provider: picked.pick.provider, model: picked.pick.model, node: picked.pick.node }]
const aligned = primaryForCodeStep(chain, 'desktop', 'desktop', [localCoder, peerCoder])
assert.equal(aligned[0].model, 'qwen2.5-coder:7b')
assert.equal(aligned[0].node, 'desktop')
assert.equal(aligned[0].provider, 'ollama')
const lines = retargetPrimaryLine(
  ['1. primary: **qwen2.5-coder:7b** — installed, 4.4 GB — on laptop (LAN peer) — coding task'],
  aligned[0],
)
assert.match(lines[0], /on desktop/)
assert.equal(/LAN peer/.test(lines[0]), false)
// The other direction still moves a local primary onto the machine that got the code step.
const toPeer = primaryForCodeStep(
  [{ provider: 'ollama', model: 'qwen2.5-coder:7b', node: 'desktop' }],
  'laptop', 'desktop', [localCoder, peerCoder],
)
assert.equal(toPeer[0].node, 'laptop')
assert.equal(toPeer[0].provider, 'peer:laptop')
// Nothing installed here: keep the peer primary instead of pointing at a missing local model.
const peerOnly = primaryForCodeStep(chain, 'desktop', 'desktop', [peerCoder])
assert.equal(peerOnly[0].node, 'laptop')
console.log('router tests passed')
