import assert from 'node:assert/strict'
import { isConversational, CHAT_SYSTEM, requestedTests, missingRequestedTests } from '../src/dsh.mjs'
import { pairingAcceptable, pairingProblem, newPairingSecret } from '../src/pairing.mjs'
import { normalizeToolArguments } from '../src/toolfix.mjs'
import { Router, resolveProvider, isAgentModel } from '../src/router.mjs'
import { goRequest, chooseGoModel, dedupeChain, chatPrefix, tidySummary, summaryWithSteps, formatJobLog, statusRequest, taskFromOffer } from '../src/jobtext.mjs'
import { isListedProject } from '../src/guard.mjs'
import { rowsFromCatalog, pullAllowed } from '../src/discover.mjs'

assert.equal(isConversational('use tools to scan the project and find bugs'), false)
assert.equal(isConversational('evaluate this code'), false)
assert.equal(isConversational('audit the tests'), false)
assert.equal(isConversational('how do I scan for bugs?'), true)
assert.match(CHAT_SYSTEM, /Never claim that you did/)

const log = formatJobLog({ id: 'abc', project: 'demo', status: 'error', model: { provider: 'ollama', model: 'qwen3:8b' }, task: 'scan', events: [{ type: 'error', text: 'model failed' }], result: '' })
assert.match(log, /status error/)
assert.match(log, /no result was recorded/)
assert.match(log, /model failed/)

assert.deepEqual(requestedTests('Write test_one.py and test_two.py and run both'), ['test_one.py', 'test_two.py'])
assert.deepEqual(missingRequestedTests(['test_one.py', 'test_two.py'], [{ command: 'python3 test_one.py', ok: true }], ['test_one.py']), ['test_two.py'])
assert.deepEqual(missingRequestedTests(['test_one.py'], [{ command: 'python3 test_one.py', ok: true }], ['test_one.py']), [])

const swapped = chooseGoModel([{ provider: 'ollama', model: 'qwen3:8b', node: 'deck' }], 'qwen3:14b', 'deck')
assert.equal(swapped.model.model, 'qwen3:14b')
assert.equal(swapped.model.provider, 'ollama')
assert.equal(swapped.chain[0].model, 'qwen3:14b')
assert.equal(goRequest('go qwen3:14b').model, 'qwen3:14b')
assert.equal(goRequest('go ahead').model, '')
assert.equal(goRequest('do it').go, true)
assert.equal(goRequest('please do').go, true)
assert.equal(goRequest('please do it').go, true)
const offer = taskFromOffer([
  { role: 'user', content: 'build a notes app in python' },
  { role: 'assistant', content: "I'll build that for you." },
  { role: 'user', content: 'do it' },
], 'do it')
assert.equal(offer, 'build a notes app in python')
assert.equal(taskFromOffer([{ role: 'assistant', content: 'Hello there.' }, { role: 'user', content: 'do it' }], 'do it'), '')

const providers = { ollama: { kind: 'ollama', baseURL: 'http://127.0.0.1:9/v1' } }
const router = new Router({ providers, defaultModel: { provider: 'auto', model: 'auto' } }, { get() { return null } })
assert.equal(resolveProvider('auto', providers), 'ollama')
assert.equal(resolveProvider('aime', providers), 'ollama')
assert.deepEqual(router.parse('aime'), { provider: 'ollama', model: 'auto' })
assert.equal(router.endpoint('auto', providers).baseURL, 'http://127.0.0.1:9/v1')
assert.equal(isAgentModel('aime'), true)

assert.equal(chatPrefix('🧭 Project override: using **ollama/qwen3:8b** (set in .aime/project.json)'), '')
assert.equal(chatPrefix('🧭 Router picked qwen3:8b'), '🧭 Router picked qwen3:8b')

assert.equal(tidySummary('Finished the edit **'), 'Finished the edit')
assert.equal(tidySummary('**done**'), '**done**')
const summary = summaryWithSteps('Worked.\n\n**Next steps**\n- deploy to production\n- email the user', ['Code', 'Ran test_one.py'])
assert.equal(summary.includes('deploy'), false)
assert.match(summary, /Ran test_one\.py/)
assert.equal(summary.includes('email'), false)

const secret = newPairingSecret()
assert.equal(pairingAcceptable(secret), true)
assert.equal(pairingProblem(secret), '')
assert.equal(pairingProblem('a'.repeat(32)), 'short')
assert.equal(pairingAcceptable('a'.repeat(32)), false)
assert.equal(pairingProblem(''), '')

const stripped = JSON.parse(normalizeToolArguments('{"command":"ls","justification":"because"}'))
assert.equal('justification' in stripped, false)
assert.equal(stripped.command, 'ls')

assert.equal(dedupeChain([{ model: 'qwen3:8b', provider: 'ollama', node: 'a' }, { model: 'qwen3:8b', provider: 'ollama', node: 'a' }]).length, 1)
assert.equal(isListedProject('fahrenheit'), true)
assert.equal(isListedProject('aime-92a34b7-xrig'), false)
assert.equal(statusRequest("what's going on").kind, 'active')
assert.equal(statusRequest('status of fahrenheit').project, 'fahrenheit')

const found = rowsFromCatalog([
  { name: 'qwen2.5-coder', tags: ['code', 'tools'], sizes: [['7b', 7.6, 4.7]], source: 'curated' },
  { name: 'llama3.2', tags: ['chat'], sizes: [['3b', 3.2, 2]], source: 'curated' },
], { query: 'coder', task: 'code', nodeMem: { ramAvailGB: 2, reclaimGB: 0 }, rc: { marginGB: 3, kvGB: 1.5 } })
assert.equal(found.length, 1)
assert.equal(found[0].model, 'qwen2.5-coder:7b')
assert.equal(found[0].fit, false)
assert.equal(pullAllowed('qwen3:14b', false), false)
assert.equal(pullAllowed('qwen3:14b', true), true)
assert.equal(pullAllowed('qwen3:14b;rm', true), false)

console.log('PASS release 1.0.4')
