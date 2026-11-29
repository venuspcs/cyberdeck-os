import assert from 'node:assert/strict'; import { profile, choose, classify, fits, describe } from '../src/models.mjs'
const mem = (ram, vram = 0, reclaim = 0) => ({ ramAvailGB: ram, vramFreeGB: vram, reclaimGB: reclaim })
const mk = (model, sizeGB, params, nodeMem, node = 'laptop', remote = false, provider = 'ollama') => ({ provider: remote ? `peer:${node}` : provider, model, node, sizeGB, remote, nodeMem, ...profile({ model, params: params + 'B', size: sizeGB * 1e9, capabilities: ['completion', 'tools'] }) })
const cd = mem(10), rig = mem(24, 8)
const C = [mk('llama3.2:3b', 2, 3.2, cd), mk('qwen2.5-coder:7b', 4.7, 7.6, cd), mk('gpt-oss:20b', 13.9, 20, cd),
           mk('qwen3-coder:30b', 19, 30, rig, 'rig', true), mk('devstral-small-2:24b', 15, 24, rig, 'rig', true)]
// tagging
assert.ok(profile({ model: 'qwen2.5-coder:7b', params: '7.6B' }).caps.code); assert.ok(profile({ model: 'gpt-oss:20b', params: '20B' }).caps.reason)
assert.ok(profile({ model: 'qwen3-coder:30b', params: '30B' }).strength > profile({ model: 'qwen2.5-coder:7b', params: '7.6B' }).strength)
// conversation -> smallest decent chat model
let d = choose(C, classify('hi', true)); assert.equal(d.pick.model, 'llama3.2:3b')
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
console.log('router tests passed')
