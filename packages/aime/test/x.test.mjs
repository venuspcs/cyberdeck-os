import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { priceOf, postAction, millsToUsd } from '../src/x/costs.mjs'
import { openVault, seal } from '../src/x/vault.mjs'
import { cleanSettings, freshBrowser, observe, releaseDraft, scoreProfile } from '../src/x/policy.mjs'
import { createService } from '../src/x/service.mjs'
import { localGate, peerPathAllowed } from '../src/guard.mjs'

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'aime-x-'))
const noon = new Date(2026, 10, 29, 12, 0, 0)
const night = new Date(2026, 10, 29, 23, 30, 0)

assert.equal(postAction('hello'), 'post')
assert.equal(millsToUsd(priceOf('post', 1)), 0.015)
assert.equal(millsToUsd(priceOf(postAction('see https://example.com'), 1)), 0.2)
assert.equal(millsToUsd(priceOf('block', 1)), 0.015)
assert.equal(millsToUsd(priceOf('dm', 1)), 0.015)
assert.equal(millsToUsd(priceOf('post_read', 1)), 0.005)
assert.equal(millsToUsd(priceOf('follower_read', 1)), 0.01)
assert.equal(millsToUsd(priceOf('user_read', 1)), 0.01)

const strong = scoreProfile({
  username: 'acct01', displayName: 'Official Support', bio: 'giveaway airdrop https://bit.ly/x',
  createdAt: '2026-11-20', followers: 2, following: 500, defaultAvatar: true, verified: false, hasUrl: true,
}, noon)
assert.ok(strong.score >= 0.75, strong.score)
const mild = scoreProfile({ username: 'acct02', displayName: 'Ada', bio: 'writes notes', createdAt: '2012-01-01', followers: 10, following: 10 }, noon)
assert.ok(mild.score < 0.75, mild.score)
assert.equal(scoreProfile({ username: 'acct03', incomplete: true }, noon).unreadable, true)
assert.equal(cleanSettings({ blockAt: 0.1, autoPost: 'yes' }).blockAt, 0.75)
assert.equal(cleanSettings({ autoPost: true }).autoPost, true)
assert.equal(cleanSettings({ delayMinSec: 0 }).delayMinSec, 3)

{
  const s = freshBrowser()
  const quiet = observe(s, s.settings, { url: 'https://x.com/acct02' }, night, () => 0)
  assert.equal(quiet.actions[0].type, 'stop')
  assert.equal(quiet.state.phase, 'quiet')
}
{
  const s = freshBrowser()
  const hit = observe(s, s.settings, { url: 'https://x.com/acct01', depth: 1, profile: { username: 'acct01', displayName: 'Official Support', bio: 'giveaway airdrop https://bit.ly/x', createdAt: '2026-11-20', followers: 2, following: 500, defaultAvatar: true, verified: false } }, noon, () => 0)
  assert.equal(hit.actions[0].type, 'block')
  assert.equal(hit.actions.some(a => a.type === 'publish'), false)
  assert.equal(hit.state.drafts[0].status, 'draft')
  assert.equal(hit.actions.at(-1).ms, 8000)
  const held = releaseDraft(hit.state, hit.state.settings, hit.state.drafts[0].id, false)
  assert.equal(held.status, 403)
  const armed = releaseDraft(hit.state, hit.state.settings, hit.state.drafts[0].id, true)
  assert.equal(armed.ok, true)
  assert.equal(armed.clickPost, false)
}
{
  const s = freshBrowser()
  s.settings = cleanSettings({ autoPost: true })
  const hit = observe(s, s.settings, { url: 'https://x.com/acct01', depth: 1, profile: { username: 'acct01', bio: 'giveaway airdrop https://bit.ly/x', createdAt: '2026-11-20', followers: 2, following: 500, defaultAvatar: true, displayName: 'Official Support' } }, noon, () => 1)
  assert.equal(hit.actions.some(a => a.type === 'publish' && a.clickPost === true), true)
  assert.equal(hit.actions.at(-1).ms, 25000)
}
{
  const s = freshBrowser()
  s.settings = cleanSettings({ profileViewsPerDay: 1 })
  observe(s, s.settings, { url: 'https://x.com/acct02', depth: 1, profile: { username: 'acct02', displayName: 'Ada', bio: 'notes', createdAt: '2012-01-01', followers: 10, following: 10 } }, noon, () => 0)
  const cap = observe(s, s.settings, { url: 'https://x.com/acct04', depth: 1, profile: { username: 'acct04', displayName: 'Bea', bio: 'notes', createdAt: '2012-01-01', followers: 10, following: 10 } }, noon, () => 0)
  assert.equal(cap.state.phase, 'capped')
}
{
  const s = freshBrowser()
  const hand = observe(s, s.settings, { url: 'https://x.com/i/flow/login', title: 'Sign in', text: 'verification code' }, noon, () => 0)
  assert.equal(hand.actions[0].type, 'handoff')
  const stuck = observe(hand.state, hand.state.settings, { url: 'https://x.com/acct02', profile: { username: 'acct02', displayName: 'Ada', bio: 'notes', createdAt: '2012-01-01' } }, noon, () => 0)
  assert.equal(stuck.actions[0].type, 'handoff')
  const back = observe(stuck.state, stuck.state.settings, { resume: true, url: 'https://x.com/home' }, noon, () => 0)
  assert.notEqual(back.actions[0].type, 'handoff')
}
{
  const s = freshBrowser()
  const list = observe(s, s.settings, { url: 'https://x.com/acct02/followers', depth: 1, cells: [{ username: 'acct05' }, { username: 'acct06' }] }, noon, () => 0)
  assert.equal(list.actions[0].type, 'scroll')
  assert.equal(list.state.queue.length, 2)
  const deep = freshBrowser()
  observe(deep, deep.settings, { url: 'https://x.com/acct02', depth: 2, profile: { username: 'acct02', displayName: 'Ada', bio: 'notes', createdAt: '2012-01-01', followers: 4, following: 4 } }, noon, () => 0)
  assert.equal(deep.queue.some(q => q.kind === 'followers'), false)
}

const dir = path.join(tmp, 'cfg')
fs.mkdirSync(dir)
seal(dir, {
  app: { clientId: 'app-client', clientSecret: 'sec-aaa' },
  accounts: [
    { id: '100', username: 'one', accessToken: 'tok-aaa', refreshToken: 'ref-aaa', expiresAt: Date.parse('2099-01-01T00:00:00Z') },
    { id: '200', username: 'two', accessToken: 'tok-bbb', refreshToken: 'ref-bbb', expiresAt: Date.parse('2099-01-01T00:00:00Z') },
  ],
  capMills: 1000, spentMills: 0, ledger: [],
})
const vaultFile = fs.readFileSync(path.join(dir, 'x-vault.json'), 'utf8')
assert.equal(vaultFile.includes('tok-aaa'), false)
assert.equal(vaultFile.includes('sec-aaa'), false)
assert.equal(fs.statSync(path.join(dir, 'x-vault.key')).mode & 0o777, 0o600)
assert.equal(fs.statSync(path.join(dir, 'x-vault.json')).mode & 0o777, 0o600)
const bad = path.join(tmp, 'bad')
fs.mkdirSync(bad)
fs.writeFileSync(path.join(bad, 'x-vault.json'), '{')
assert.throws(() => openVault(bad), /corrupt/)

function mock(routes) {
  const seen = []
  const fn = async (url, opts = {}) => {
    const u = String(url)
    seen.push({ url: u, method: opts.method, auth: opts.headers?.authorization || '', body: opts.body == null ? '' : String(opts.body) })
    const hit = routes.find(r => u.includes(r.p) && (!r.method || r.method === opts.method))
    if (!hit) return { ok: false, status: 404, text: async () => '{}' }
    return { ok: hit.ok !== false, status: hit.status || 200, text: async () => JSON.stringify(hit.json) }
  }
  fn.seen = seen
  return fn
}
const fetchImpl = mock([
  { p: '/2/tweets', method: 'POST', json: { data: { id: '900' } } },
  { p: '/2/' + 'users/by/username/', json: { data: { id: '300', username: 'other' } } },
  { p: '/2/dm_conversations/', method: 'POST', json: { data: { dm_event_id: 'd1' } } },
  { p: '/blocking', method: 'POST', json: { data: { blocking: true } } },
  { p: '/mentions', json: { data: [{ id: 'm1' }] } },
  { p: '/followers', json: { data: [{ id: '300' }] } },
  { p: '/2/oauth2/token', method: 'POST', json: { access_token: 'tok-ccc', refresh_token: 'ref-ccc', expires_in: 7200 } },
  { p: '/2/' + 'users/me', json: { data: { id: '400', username: 'four', name: 'Four' } } },
])
const svc = createService({ dir, fetch: fetchImpl, now: () => Date.parse('2026-11-29T18:00:00Z'), port: 8765, rng: () => 0 })
const listed = svc.accounts()
assert.equal(listed.length, 2)
assert.equal(JSON.stringify(listed).includes('tok-aaa'), false)
assert.equal(svc.app().hasSecret, true)
assert.equal(svc.app().clientSecret, undefined)
const low = createService({ dir: path.join(tmp, 'low'), fetch: fetchImpl, port: 8765 })
fs.mkdirSync(path.join(tmp, 'low'))
low.setApp({ clientId: 'app-client' })
low.setCap(0.01)
await assert.rejects(() => low.post({ accountId: '100', text: 'hi' }), e => e.status === 402)

const posted = await svc.post({ accountId: '100', text: 'hello from this account' })
assert.equal(posted.estimateUsd, 0.015)
assert.equal(posted.result.id, '900')
assert.equal(fetchImpl.seen.at(-1).auth, 'Bearer tok-aaa')
assert.equal(fetchImpl.seen.some(s => s.auth.includes('tok-bbb') && s.url.includes('/2/tweets')), false)
const pricey = await svc.post({ accountId: '200', text: 'look https://example.com/a' })
assert.equal(pricey.estimateUsd, 0.2)
assert.equal(fetchImpl.seen.at(-1).auth, 'Bearer tok-bbb')
await assert.rejects(() => svc.post({ accountId: '999', text: 'nope' }), e => e.status === 404)
const before = fetchImpl.seen.length
await svc.dm({ accountId: '100', to: 'other', text: 'note' })
assert.ok(fetchImpl.seen.slice(before).every(s => s.auth === 'Bearer tok-aaa'))
assert.ok(fetchImpl.seen.slice(before).some(s => s.url.includes('/2/dm_conversations/with/300/messages')))
await svc.block({ accountId: '100', targetId: '300' })
assert.equal(fetchImpl.seen.at(-1).auth, 'Bearer tok-aaa')
const started = svc.oauthStart({ label: 'desk' })
assert.equal(started.url.includes('sec-aaa'), false)
assert.equal(started.url.includes('code_challenge='), true)
assert.equal(started.url.includes('code_verifier'), false)
const state = new URL(started.url).searchParams.get('state')
assert.equal(await svc.oauthCallback('c', state), true)
const after = svc.accounts()
assert.ok(after.some(a => a.id === '400' && a.username === 'four'))
assert.equal(JSON.stringify(after).includes('tok-ccc'), false)
assert.equal(fs.readFileSync(path.join(dir, 'x-vault.json'), 'utf8').includes('tok-ccc'), false)

const gate = localGate({ method: 'GET', path: '/api/x/oauth/callback', remoteAddress: '127.0.0.1', host: '127.0.0.1:8765', origin: 'https://example.com', secFetchSite: 'cross-site' })
assert.equal(gate.ok, true)
const denied = localGate({ method: 'POST', path: '/api/x/post', remoteAddress: '127.0.0.1', host: '127.0.0.1:8765', origin: 'https://example.com', secFetchSite: 'cross-site' })
assert.equal(denied.ok, false)
assert.equal(peerPathAllowed('/api/x/post'), false)
assert.equal(peerPathAllowed('/api/x/browser/observe'), false)

const browser = svc.browserObserve({ url: 'https://x.com/i/flow/two-factor', title: 'Code', text: 'Enter your code' })
assert.equal(browser.actions[0].type, 'handoff')
assert.match(browser.warning, /against X rules/)
const pub = svc.browserSettings({ autoPost: false })
assert.equal(pub.settings.autoPost, false)

console.log('PASS x accounts, spend cap, and browser policy')
