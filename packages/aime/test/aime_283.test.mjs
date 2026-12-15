// AIME 2.8.3 tests: cancel a Hugging Face download, coin note in Stock Tracker, firewall line, login page text
import assert from 'node:assert/strict'
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'
import * as A from '../src/aime28.mjs'
import { hfDownload, hfCancel, hfJobs } from '../src/llamacpp.mjs'
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'aime283-'))

// 1. cancel a running download: partial file deleted, job reports cancelled, nothing left running
const slow = async (url, opts) => ({ ok: true, headers: { get: () => '100000' }, body: (async function* () { for (let i = 0; i < 100; i++) { await new Promise(r => setTimeout(r, 20)); if (opts.signal.aborted) throw new Error('aborted'); yield Buffer.from(i === 0 ? 'GGUF' + 'x'.repeat(1000) : 'y'.repeat(1000)) } })() })
const p1 = hfDownload('a/b', 'm.gguf', dir, { fetchImpl: slow })
await new Promise(r => setTimeout(r, 150))
assert.ok(fs.existsSync(path.join(dir, 'a__b__m.gguf.part')), 'partial file exists while downloading')
await assert.rejects(() => hfDownload('a/b', 'm.gguf', dir, { fetchImpl: slow }), /already downloading/)
assert.deepEqual(hfCancel('a/b', 'm.gguf'), ['m.gguf'])
const st = await p1
assert.equal(st.error, 'cancelled'); assert.equal(st.done, false)
assert.deepEqual(fs.readdirSync(dir), [], 'partial file deleted, nothing kept')
assert.equal(hfJobs.size, 0)
assert.deepEqual(hfCancel(), [], 'nothing left to cancel')
// a finished download still works afterwards (and can start again with the same name)
const quick = async () => ({ ok: true, headers: { get: () => '9' }, body: (async function* () { yield Buffer.from('GGUFabcde') })() })
const st2 = await hfDownload('a/b', 'm.gguf', dir, { fetchImpl: quick }); assert.ok(st2.done && !st2.error); assert.ok(fs.existsSync(st2.dest))
const srv = fs.readFileSync(new URL('../src/server.mjs', import.meta.url), 'utf8')
assert.ok(srv.includes("'/api/engine/hf/cancel'") && srv.includes('hfCancel(') && srv.includes('gatherOnly'))

// 2. Stock Tracker: BTC is a fund here, with a note and the coin price as an extra source
assert.match(A.coinNote('BTC', 'Grayscale Bitcoin Mini Trust ETF'), /BTC here is the stock\/fund quote for Grayscale Bitcoin Mini Trust ETF, not the coin\. For the coin, use Crypto Watch/)
assert.match(A.coinNote('ETH', ''), /ETH here is a stock or fund ticker, not the coin/)
const fakeFetch = async url => {
  url = String(url); const j = o => ({ ok: true, status: 200, headers: { get: () => 'application/json' }, json: async () => o, text: async () => JSON.stringify(o) })
  if (/finance\.yahoo\.com.*\/(BTC|MSFT)\?/.test(url)) { const t = /BTC/.test(url) ? 'BTC' : 'MSFT'; return j({ chart: { result: [{ meta: { regularMarketPrice: 30.5, chartPreviousClose: 30, currency: 'USD', longName: t === 'BTC' ? 'Grayscale Bitcoin Mini Trust ETF' : 'Microsoft Corporation' } }] } }) }
  if (/coingecko.*simple\/price/.test(url)) return j({ bitcoin: { usd: 99000, usd_24h_change: 1 } })
  return { ok: true, status: 200, headers: { get: () => 'text/html' }, text: async () => '<html></html>', json: async () => ({}) }
}
const g = await A.gather('Stock Tracker', 'BTC MSFT', { fetchImpl: fakeFetch })
assert.ok(g.notes.some(n => /BTC here is the stock\/fund quote for Grayscale Bitcoin Mini Trust ETF/.test(n)), JSON.stringify(g.notes))
assert.ok(g.sources.some(s => s.title === 'bitcoin price (CoinGecko)'), 'coin price added as an extra source')
assert.ok(!g.notes.some(n => /MSFT here/.test(n)), 'MSFT is not a coin')
assert.ok(g.sources.some(s => /MSFT quote/.test(s.title)) && g.sources.some(s => /BTC quote/.test(s.title)), 'the stock quotes are kept')

// 3. firewall line for phones
assert.equal(A.ipv4Cidr('192.' + '168.12.34', '255.255.255.0'), '192.' + '168.12.0/24')
assert.equal(A.ipv4Cidr('10.' + '1.2.3', '255.255.0.0'), '10.' + '1.0.0/16')
assert.deepEqual(A.lanSubnets({ eth0: [{ family: 'IPv4', internal: false, address: '192.' + '168.12.7', netmask: '255.255.255.0' }], lo: [{ family: 'IPv4', internal: true, address: '127.0.0.1', netmask: '255.0.0.0' }], br: [{ family: 'IPv4', internal: false, address: '8.8.4.4', netmask: '255.255.255.0' }] }), ['192.' + '168.12.0/24'])
assert.deepEqual(A.lanSubnets({ a: [{ family: 'IPv4', internal: false, address: '172.' + '18.0.1', netmask: '255.255.0.0' }], b: [{ family: 'IPv4', internal: false, address: '192.' + '168.12.7', netmask: '255.255.255.0' }] }), ['192.' + '168.12.0/24'], 'Docker bridges are left out')
assert.equal(A.ufwLine('192.' + '168.12.0/24', 8770), 'sudo ufw allow from 192.' + '168.12.0/24 to any port 8770 proto tcp')
const lc = new A.LanChat({ dataDir: dir, chatFn: async () => 'x', port: 18900 + Math.floor(Math.random() * 90) })
const s = lc.status(); assert.ok(['active', 'inactive', 'unknown'].includes(s.firewall.ufw) && Array.isArray(s.firewall.lines))

// 4. login page text
assert.match(A.LAN_PAGE, /Hardware tab, LAN web chat/); assert.ok(!/Peers tab/.test(A.LAN_PAGE))
// 5. Repair mode only on a live boot
assert.equal(A.liveBootFrom('BOOT_IMAGE=/casper/vmlinuz boot=casper quiet splash', false).live, true)
assert.equal(A.liveBootFrom('BOOT_IMAGE=/live/vmlinuz boot=live components quiet', false).live, true)
assert.equal(A.liveBootFrom('root=UUID=1234 ro quiet splash', true).live, true, '/run/live exists')
assert.equal(A.liveBootFrom('BOOT_IMAGE=/boot/vmlinuz-6.8 root=UUID=abcd ro quiet splash', false).live, false, 'installed system')
assert.equal(A.liveBootFrom('', false).live, false); assert.equal(A.liveBootFrom(undefined, false).live, false)
assert.equal(typeof A.liveBoot().live, 'boolean')
assert.ok(srv.includes("'/api/hardware/live'"))
// 6. storage readout counts real chat data, recursively
import * as FS from '../src/faststore.mjs'
const dd = fs.mkdtempSync(path.join(os.tmpdir(), 'aime283h-'))
fs.mkdirSync(path.join(dd, 'jobs')); fs.mkdirSync(path.join(dd, 'cache', 'chats', 'deep'), { recursive: true })
fs.writeFileSync(path.join(dd, 'memory-history.json'), 'x'.repeat(1000)); fs.writeFileSync(path.join(dd, 'gui-state.json'), 'y'.repeat(500)); fs.writeFileSync(path.join(dd, 'jobs', 'a.json'), 'z'.repeat(300)); fs.writeFileSync(path.join(dd, 'cache', 'chats', 'deep', 'slot.bin'), 'q'.repeat(2000)); fs.writeFileSync(path.join(dd, 'cache', 'chats', 'notes.txt'), 'n'.repeat(10))
fs.symlinkSync('/etc', path.join(dd, 'jobs', 'link'))
assert.deepEqual(FS.cacheStats(path.join(dd, 'cache')), { dir: path.join(dd, 'cache'), files: 2, bytes: 2010 }, 'counts every file in subfolders')
const hs = FS.historyStats(dd); assert.equal(hs.files, 5); assert.equal(hs.bytes, 3810); assert.equal(hs.parts.find(p => p.name === 'Jobs').files, 1, 'links are not followed')
assert.deepEqual(FS.treeStats(path.join(dd, 'nope')), { files: 0, bytes: 0 })
assert.ok(srv.includes('history: FS.historyStats(DATA_DIR)'))
fs.rmSync(dd, { recursive: true, force: true })
fs.rmSync(dir, { recursive: true, force: true }); console.log('aime_283 ok')
