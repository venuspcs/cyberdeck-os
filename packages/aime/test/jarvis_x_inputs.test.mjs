// The X scan acts on the account whose page it is on, never on a name found in the page text.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { cleanSettings, freshBrowser, observe, profileUser } from '../src/x/policy.mjs'

assert.equal(profileUser('https://x.com/acct01'), 'acct01')
assert.equal(profileUser('https://x.com/acct01/'), 'acct01')
assert.equal(profileUser('https://x.com/acct01/followers'), '')
assert.equal(profileUser('https://x.com/home'), '')
assert.equal(profileUser('https://example.com/acct01'), '')

const noon = new Date('2026-12-01T12:00:00')
const scam = { displayName: '@SomeBrand', verified: false, bio: 'giveaway airdrop https://bit.ly/x', createdAt: '2026-11-20', followers: 2, following: 500, defaultAvatar: true }
const fresh = () => { const s = freshBrowser(); s.settings = cleanSettings({ autoPost: true }); return s }

// The old page script read "@SomeBrand" out of the display name and reported it as the handle.
let s = fresh()
let out = observe(s, s.settings, { url: 'https://x.com/acct01', depth: 1, profile: { ...scam, username: 'SomeBrand' } }, noon, () => 0)
assert.equal(out.actions.some(a => a.type === 'block' || a.type === 'publish'), false, 'a name from the page text was acted on')
assert.equal(out.state.phase, 'needs_human', 'the scan stops when the page text names another account')
assert.equal(out.state.drafts.length, 0, 'no warning was drafted for the other account')

// With no handle from the page at all, the address is enough, and the block is for that account.
s = fresh()
out = observe(s, s.settings, { url: 'https://x.com/acct01', depth: 1, profile: { ...scam, username: 'acct01' } }, noon, () => 0)
const acted = out.actions.filter(a => a.type === 'block' || a.type === 'publish')
assert.ok(acted.length, 'a scam-pattern profile is still handled')
assert.ok(acted.every(a => a.username === 'acct01'), 'every action names the account in the address')
assert.ok(out.state.drafts.every(d => d.username === 'acct01' && !d.text.includes('SomeBrand')), 'the warning names the account in the address')

// The page script takes the handle from the address.
const page = fs.readFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'desktop', 'xpage.py'), 'utf8')
const js = page.slice(page.indexOf('EXTRACT_JS = r"""') + 17, page.indexOf('"""', page.indexOf('EXTRACT_JS = r"""') + 17))
const el = text => ({ innerText: text })
const run = (pathname, nameText) => new Function('location', 'document', 'return ' + js.trim())(
  { href: 'https://x.com' + pathname, pathname },
  { title: 't', body: { innerText: '' }, querySelectorAll: () => [], querySelector: sel => sel.includes('UserName') ? el(nameText) : sel.includes('UserDescription') ? el('bio') : null })
assert.equal(run('/acct01', '@SomeBrand\n@acct01').profile.username, 'acct01', 'the handle is read from the address')
assert.equal(run('/acct01', '@SomeBrand\n@acct01').profile.displayName.startsWith('@SomeBrand'), true)
assert.equal(run('/i/flow/login', '@SomeBrand').profile.incomplete, true, 'no handle on a page that is not a profile')
console.log('PASS x scan handle')

// Follower cells: the handle is the cell's own profile link, never a link inside the bio text.
const anchor = (href, inBio = false, inAvatar = false) => ({ getAttribute: () => href, closest: sel => (inBio && /UserDescription/i.test(sel)) ? {} : null, inAvatar })
const cell = (links, text = '') => ({ innerText: text, querySelectorAll: () => links, querySelector: sel => sel.includes('UserAvatar-Container') ? (links.find(a => a.inAvatar) || null) : null })
const runCells = cells => new Function('location', 'document', 'return ' + js.trim())(
  { href: 'https://x.com/acct01/followers', pathname: '/acct01/followers' },
  { title: 't', body: { innerText: '' }, querySelector: () => null, querySelectorAll: sel => sel.includes('UserCell') ? cells : [] }).cells
let got = runCells([cell([anchor('/SomeBrand', true), anchor('/real_user', false, true), anchor('/real_user')], 'Real User @real_user  see @SomeBrand')])
assert.equal(got[0].username, 'real_user', 'a bio link that comes first is not taken as the handle')
got = runCells([cell([anchor('/SomeBrand', true), anchor('/real_user'), anchor('/real_user')])])
assert.equal(got[0].username, 'real_user', 'with no avatar container, the link the avatar and name share is used')
got = runCells([cell([anchor('/SomeBrand', true)])])
assert.equal(got[0].username, '', 'a cell with only a bio link gives no handle')
console.log('PASS x follower cells')
