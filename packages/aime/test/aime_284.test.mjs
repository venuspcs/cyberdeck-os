// AIME 2.8.4: live bot progress + Cancel, Team (planner, workers, reviewer), Ask AIME launcher.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import * as A from '../src/aime28.mjs'
const HERE = path.dirname(fileURLToPath(import.meta.url))

// plain-words steps for each web call
assert.equal(A.stepText('https://api.fxtwitter.com/someone'), 'Fetching the X profile…')
assert.equal(A.stepText('https://html.duckduckgo.com/html/?q=x'), 'Searching the web…')
assert.equal(A.stepText('https://news.google.com/rss/search?q=x'), 'Reading Google News…')
assert.equal(A.stepText('https://api.coingecko.com/api/v3/search?query=eth'), 'Looking up the coin…')
assert.equal(A.stepText('https://example.org/page'), 'Reading example.org…')

// stepFetch reports steps and refuses after cancel
{ const steps = []; const ctl = new AbortController(); let seen = null
  const f = A.stepFetch(async (u, o) => { seen = o; return { ok: true } }, t => steps.push(t), ctl.signal)
  await f('https://api.fxtwitter.com/a', { headers: {} }); assert.deepEqual(steps, ['Fetching the X profile…']); assert.ok(seen.signal, 'run signal passed down')
  ctl.abort(); await assert.rejects(f('https://html.duckduckgo.com/'), /cancelled/) }

// gather reports its steps and stops when cancelled
{ const steps = []; const fake = async () => ({ ok: false, status: 404, text: async () => '', json: async () => ({}) })
  await A.gather('Local News', 'Robertsdale', { fetchImpl: fake, onStep: t => steps.push(t) }); assert.ok(steps.length >= 1, 'a step was shown'); assert.ok(steps.some(s => /Google News|web/.test(s)))
  const ctl = new AbortController(); ctl.abort(); let calls = 0
  const g = await A.gather('Local News', 'Robertsdale', { fetchImpl: async () => { calls++; return fake() }, signal: ctl.signal }); assert.equal(calls, 0, 'nothing fetched after cancel'); assert.equal(g.reached, false) }

// BotRuns: steps, elapsed, cancel, finish, sweep
{ let t = 1000; const R = new A.BotRuns({ now: () => t, keepMs: 5000 })
  const r = R.start('abcdef123', 'Scam Hunter'); assert.equal(r.id, 'abcdef123')
  t += 2000; R.step(r.id, 'Fetching the X profile…'); R.step(r.id, 'Fetching the X profile…')
  let s = R.status(r.id); assert.equal(s.state, 'running'); assert.equal(s.elapsedMs, 2000); assert.equal(s.step, 'Fetching the X profile…'); assert.equal(s.steps.length, 2, 'repeats collapse')
  assert.equal(R.cancel(r.id), true); assert.ok(r.ctl.signal.aborted); R.finish(r.id, 'done'); assert.equal(R.status(r.id).state, 'cancelled')
  t += 1000; const frozen = R.status(r.id).elapsedMs; t += 3000; assert.equal(R.status(r.id).elapsedMs, frozen, 'clock stops when finished')
  const bad = R.start('../../etc', 'x'); assert.match(bad.id, /^run-/, 'unsafe ids replaced')
  R.finish(bad.id, 'done'); t += 6000; R.start('zzzzzz1', 'y'); assert.equal(R.status(r.id), null, 'old runs swept'); assert.equal(R.cancel('nope'), false) }

// parsePlan
assert.deepEqual(A.parsePlan('Here: ["List needs", "Price items", "Make the list"]'), ['List needs', 'Price items', 'Make the list'])
assert.deepEqual(A.parsePlan('1. Find water\n2. Find food\n- Pack it'), ['Find water', 'Find food', 'Pack it'])
assert.equal(A.parsePlan('["a1 step","b2 step","c3 step","d4 step","e5 step","f6 step"]', 4).length, 4)

// runTeam: planner -> one worker call per step -> reviewer
{ const roles = []; const steps = []
  const chat = async (m, role) => { roles.push(role); if (role === 'planner') return '["Water", "Food"]'; if (role === 'worker') return 'did ' + m[1].content.split('Your step: ')[1]; return 'Review: none\nAnswer: Final kit list.' }
  const out = await A.runTeam('Make a kit', { chat, onStep: t => steps.push(t) })
  assert.deepEqual(roles, ['planner', 'worker', 'worker', 'reviewer']); assert.deepEqual(out.plan, ['Water', 'Food']); assert.deepEqual(out.results, ['did Water', 'did Food'])
  assert.equal(out.answer, 'Final kit list.'); assert.equal(out.review, 'none'); assert.ok(steps[0].startsWith('Planner')); assert.ok(steps.some(s => /step 2 of 2/.test(s))); assert.ok(steps.at(-1).startsWith('Reviewer'))
  const ctl = new AbortController(); let n = 0
  await assert.rejects(A.runTeam('x task', { chat: async (m, role) => { n++; if (role === 'planner') { ctl.abort(); return '["a step","b step"]' } return 'z' }, signal: ctl.signal }), /cancelled/); assert.equal(n, 1, 'no worker after cancel')
  await assert.rejects(A.runTeam('', { chat }), /no task/) }

// server routes and the launcher
const srv = fs.readFileSync(path.join(HERE, '../src/server.mjs'), 'utf8')
for (const r of ["'/api/bots/progress'", "'/api/bots/cancel'", "'/api/team/run'", 'botRuns.start(b.runId']) assert.ok(srv.includes(r), r)
assert.ok(!srv.includes("A28.gather(bot, input)"), 'every starter gather reports progress')
const ask = fs.readFileSync(path.join(HERE, '../flatpak/io.github.venuspcs.AIME.Ask.desktop'), 'utf8'); assert.match(ask, /Exec=aime-launch --ask/); assert.match(ask, /Name=Ask AIME/)
assert.match(fs.readFileSync(path.join(HERE, '../flatpak/io.github.venuspcs.AIME.yml'), 'utf8'), /AIME\.Ask\.desktop -t \/app\/share\/applications/)
assert.match(fs.readFileSync(path.join(HERE, '../flatpak/io.github.venuspcs.AIME.desktop'), 'utf8'), /\[Desktop Action ask\]/)
{ const i = srv.indexOf('const OUT = (code, obj) =>'); assert.ok(i > 0); const body = srv.slice(i, srv.indexOf('\n', i)).split('const OUT = (code, obj) =>')[1]; assert.ok(!body.includes('OUT('), 'OUT never calls itself (2.8.4 stack overflow)'); assert.ok(body.includes('send(res, code')) }
console.log('aime_284 ok')
