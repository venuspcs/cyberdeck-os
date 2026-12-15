// AIME 2.8.1 tests: LAN chat model order, X profile fallback, stock + crypto sources, your own bots
import assert from 'node:assert/strict'
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'
import * as A from '../src/aime28.mjs'
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'aime281-'))
// 1: model order (Rig: 8 GB GPU) - qwen3:8b first, not the 19 GB model that failed with HTTP 500
const rig = [{ name: 'all-minilm:latest', sizeGB: 0 }, { name: 'llama3.2-aime:3b', sizeGB: 2 }, { name: 'qwen3:14b', sizeGB: 9.3 }, { name: 'inkling-2-mini:latest', sizeGB: 19 }, { name: 'qwen4:35b-a3b', sizeGB: 37 }, { name: 'qwen3:8b', sizeGB: 5.2 }, { name: 'qwen3:4b', sizeGB: 2.5 }, { name: 'llama3.2:3b', sizeGB: 2 }]
const order = A.rankBotModels(rig, { vramGB: 8, ramGB: 20 }); assert.equal(order[0], 'qwen3:8b'); assert.ok(!order.includes('llama3.2:3b') && !order.includes('qwen4:35b-a3b')); assert.ok(order.indexOf('qwen3:14b') < order.indexOf('inkling-2-mini:latest'))
assert.ok(A.rankBotModels(rig, { vramGB: 0, ramGB: 4, allowTiny: true }).includes('llama3.2:3b'))
// 2: X profile: fxtwitter 404 -> vxtwitter
const vx = { created_at: 'Wed May 28 2025', description: 'Air Force Veteran', followers_count: 3763, following_count: 4656, name: 'angelastarlett', screen_name: 'angelastarstars', tweet_count: 2786 }
let calls = []
const f404 = async u => { calls.push(String(u)); if (String(u).includes('fxtwitter')) return { ok: false, status: 404, text: async () => '' }; if (String(u).includes('vxtwitter')) return { ok: true, text: async () => JSON.stringify(vx) }; return { ok: true, text: async () => '' } }
const p = await A.xProfile('angelastarstars', f404); assert.equal(p.followers, 3763); assert.equal(p.bio, 'Air Force Veteran'); assert.equal(calls.filter(u => u.includes('fxtwitter')).length, 2, 'one retry')
await assert.rejects(A.xProfile('x', async () => ({ ok: false, status: 404, text: async () => '' })), /fxtwitter.*vxtwitter/)
const g = await A.gather('Scam Hunter', 'https://x.com/angelastarstars', { fetchImpl: f404 }); assert.ok(g.reached); assert.match(g.data, /Air Force Veteran/)
// 4: stock quotes: Yahoo first, Stooq fallback
const yj = { chart: { result: [{ meta: { currency: 'USD', symbol: 'MSFT', regularMarketPrice: 512.3, chartPreviousClose: 500, regularMarketTime: 1797100000, regularMarketDayLow: 498, regularMarketDayHigh: 515 } }] } }
assert.match(A.parseYahoo(yj, 'MSFT').text, /MSFT 512\.3 USD.*change 2\.46%/); assert.equal(A.parseYahoo({ chart: { result: null } }, 'X'), null)
assert.deepEqual(A.tickers('$msft, aapl'), ['MSFT', 'AAPL'])
const q1 = await A.stockQuote('MSFT', async u => String(u).includes('yahoo') ? { ok: true, text: async () => JSON.stringify(yj) } : { ok: false, status: 500, text: async () => '' }); assert.match(q1.title, /Yahoo/)
const q2 = await A.stockQuote('MSFT', async u => String(u).includes('stooq') ? { ok: true, text: async () => 'Symbol,Date\nMSFT.US,2026-12-11,22:00,500,515,498,512,1000' } : { ok: false, status: 429, text: async () => '' }); assert.match(q2.title, /Stooq/)
// 5: crypto: $btc -> bitcoin, never btc25
for (const s of ['$btc', 'BTC', 'bitcoin', '$BTC']) assert.equal(A.COINS[A.coinQuery(s)] || A.coinQuery(s), 'bitcoin', s)
assert.equal(A.COINS[A.coinQuery('$eth')], 'ethereum')
const search = { coins: [{ id: 'btc25', symbol: 'BTC25', name: 'BTC25', market_cap_rank: null }, { id: 'batcat', symbol: 'BTC', name: 'batcat', market_cap_rank: 3000 }, { id: 'bitcoin', symbol: 'BTC', name: 'Bitcoin', market_cap_rank: 1 }] }
assert.equal(A.bestCoin(search, '$btc').id, 'bitcoin')
let asked = []; const cg = async u => { asked.push(String(u)); return { ok: true, text: async () => JSON.stringify({ bitcoin: { usd: 97000 } }) } }
const cp = await A.coinPrice('$btc', cg); assert.equal(cp.id, 'bitcoin'); assert.ok(!asked.some(u => u.includes('/search')), 'known tickers skip the search')
// 6: your own bots
const paths = { base: path.join(dir, 'AIME') }; const file = A.botsFile(dir, paths); assert.equal(file, path.join(dir, 'AIME', 'Bots', 'bots.json')); assert.equal(A.botsFile(dir, null), path.join(dir, 'bots.json'))
const b = A.saveBot(file, { name: 'Garden Helper', description: 'zone 8b', prompt: 'You are Garden Helper.', web: true, model: 'qwen3:8b' }); assert.ok(b.id && b.web)
A.saveBot(file, { ...b, description: 'zone 8b, Alabama' }); assert.equal(A.loadBots(file).length, 1); assert.equal(A.loadBots(file)[0].description, 'zone 8b, Alabama')
assert.throws(() => A.saveBot(file, { name: 'Scam Hunter' }), /starter bot/); assert.throws(() => A.saveBot(file, { name: 'garden helper' }), /already have/); assert.throws(() => A.saveBot(file, { name: '' }), /name/)
assert.throws(() => A.deleteBot(file, 'Scam Hunter'), /starter bots cannot be deleted/); assert.ok(A.deleteBot(file, b.id)); assert.equal(A.loadBots(file).length, 0)
assert.match(A.customPrompt({ name: 'X', prompt: 'Be X.' }, 'hi', { data: '[1] a', notes: [] }), /Be X\.[\s\S]*ONLY the data[\s\S]*Request: hi/)
const srv = fs.readFileSync(new URL('../src/server.mjs', import.meta.url), 'utf8')
assert.match(srv, /version: '2\.8\.[1234567]'/); assert.ok(srv.includes("'/api/bots/delete'")); assert.match(srv, /for \(const m of list\.slice\(0, 3\)\)/)
const bp = A.botPrompt('Scam Hunter', 'x', { data: '[1] X profile {"joined":"Wed May 28 14:45:17 +0000 2025"}', notes: [] }, new Date('2026-12-12T18:00:00')); assert.match(bp, /Today is Sat Dec 12 2026/); assert.match(bp, /about 18 months old/); assert.match(bp, /NOT by itself a scam sign/)
fs.rmSync(dir, { recursive: true, force: true }); console.log('aime_281 ok')
