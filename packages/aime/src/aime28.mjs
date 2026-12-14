// AIME 2.8.0: save locations, web bots that really check, Hugging Face file picker, LAN web chat with a PIN,
// Hardware (boards, GPU, drive speed, repair checks, GPU compute), Gutenberg ebooks, ZIM updates, Ask Cyberdeck, MOBI.
import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os'; import http from 'node:http'; import crypto from 'node:crypto'; import zlib from 'node:zlib'
import { spawnSync, spawn } from 'node:child_process'
import { parseDdg } from './research.mjs'

// ---------------- A1 save locations
const SYS = /^\/(etc|proc|sys|dev|boot|root|run\/host|usr|bin|sbin|lib|lib64|var|app|opt)(\/|$)/
export function validBase(base) { if (!base) return ''; const a = path.resolve(String(base)); return (a === '/' || SYS.test(a)) ? '' : a }
export function pathsFor(base) { return { base, projects: path.join(base, 'Projects'), library: path.join(base, 'Library'), downloads: path.join(base, 'Downloads') } }
export function loadPaths(dataDir) { try { const p = JSON.parse(fs.readFileSync(path.join(dataDir, 'paths.json'), 'utf8')); return p && p.base ? p : null } catch { return null } }
export function savePaths(dataDir, base, { pending = false } = {}) {
  const a = validBase(base); if (!a) throw new Error('pick a folder of your own (system folders are not allowed)')
  const p = pathsFor(a)
  if (!pending) { for (const d of [p.projects, p.library, p.downloads]) fs.mkdirSync(d, { recursive: true }); fs.accessSync(a, fs.constants.W_OK) }
  fs.mkdirSync(dataDir, { recursive: true }); fs.writeFileSync(path.join(dataDir, 'paths.json'), JSON.stringify({ ...p, chosen: new Date().toISOString() }, null, 1)); return p
}
export function readyPaths(p) { if (!p) return null; try { for (const d of [p.projects, p.library, p.downloads]) fs.mkdirSync(d, { recursive: true }); return p } catch { return null } }
export function defaultProjects(dataDir, home = os.homedir()) { const legacy = path.join(home, 'AIME-Projects'); try { if (fs.readdirSync(legacy).length) return legacy } catch {} return path.join(dataDir, 'projects') }
export function moveContents(src, dst) {
  const moved = []; let list = []; try { list = fs.readdirSync(src) } catch { return moved }
  fs.mkdirSync(dst, { recursive: true })
  for (const n of list) {
    const a = path.join(src, n); let b = path.join(dst, n); if (fs.existsSync(b)) b = path.join(dst, n + '-moved-' + Date.now())
    try { fs.renameSync(a, b) } catch { fs.cpSync(a, b, { recursive: true, preserveTimestamps: true }); fs.rmSync(a, { recursive: true, force: true }) }
    moved.push(n)
  }
  try { fs.rmdirSync(src) } catch { /* a Flatpak-mounted folder can't be removed from inside; the user may delete it */ }
  return moved
}

// ---------------- A6 router skip list
export function dedupeSkipped(skipped) {
  const by = new Map(); let free = 0
  for (const s of skipped || []) {
    const m = String(s.fit?.why || '').match(/([\d.]+)\s*GB\s*(?:free|available)/i); if (m) free = Math.max(free, +m[1])
    if (!by.has(s.c?.model)) by.set(s.c?.model, s)
  }
  return { list: [...by.values()], freeGB: free }
}

// ---------------- A2 web bots
export const WEB_BOTS = ['Scam Hunter', 'Local News', 'Stock Tracker', 'Crypto Watch']
export function xHandle(input) {
  const s = String(input || '').trim()
  const m = s.match(/(?:x\.com|twitter\.com)\/@?([A-Za-z0-9_]{1,15})(?:[\/?#]|$)/i) || s.match(/^@([A-Za-z0-9_]{1,15})$/)
  if (!m) return ''; return /^(home|search|explore|i|intent|share|hashtag|settings|messages)$/i.test(m[1]) ? '' : m[1]
}
const UA = { 'user-agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36', 'accept-language': 'en-US,en;q=0.9', accept: 'application/json,text/html;q=0.9,*/*;q=0.8' }   // 2.8.2: a real browser user agent
export const APP_UA = { 'user-agent': 'AIME/3.0.0 (offline AI assistant; +https://github.com/venuspcs/cyberdeck-os)', accept: 'application/json' }
// 2.8.2: a browser user agent first; some public APIs (vxtwitter) block browser-looking requests with 403, so a 403/429 retries once as AIME.
async function getText(url, f, t = 9000, headers = UA) { let r = await f(url, { headers, signal: AbortSignal.timeout(t) }); if ((r.status === 403 || r.status === 429) && headers !== APP_UA) r = await f(url, { headers: APP_UA, signal: AbortSignal.timeout(t) }); if (!r.ok) throw new Error('HTTP ' + r.status); return r.text() }
async function getJson(url, f, t = 9000, headers = UA) { return JSON.parse(await getText(url, f, t, headers)) }
export function parseRss(xml) { return [...String(xml || '').matchAll(/<item>([\s\S]*?)<\/item>/g)].map(m => { const g = k => ((m[1].match(new RegExp('<' + k + '[^>]*>([\\s\\S]*?)<\\/' + k + '>')) || [])[1] || '').replace(/<!\[CDATA\[|\]\]>/g, '').replace(/<[^>]+>/g, ' ').replace(/&amp;/g, '&').replace(/&#39;|&apos;/g, "'").replace(/&quot;/g, '"').trim(); return { kind: 'web', title: g('title'), where: g('link'), text: (g('pubDate') + ' ' + g('description')).slice(0, 400) } }).filter(x => x.title) }
async function news(q, f) { try { return parseRss(await getText('https://news.google.com/rss/search?q=' + encodeURIComponent(q) + '&hl=en-US&gl=US&ceid=US:en', f)).slice(0, 6) } catch { return [] } }
async function ddg(q, f) { let r = []; try { r = parseDdg(await getText('https://html.duckduckgo.com/html/?q=' + encodeURIComponent(q), f)).slice(0, 6) } catch {} return r.length ? r : news(q, f) }   // 2.8.0: Google News RSS when DuckDuckGo gives nothing
export function vxUser(j) { if (!j || !j.screen_name) return null; return { handle: j.screen_name, name: j.name, bio: j.description, followers: j.followers_count, following: j.following_count, posts: j.tweet_count, joined: j.created_at, verified: false, location: j.location || '', website: '', protected: !!j.protected } }
async function retry(fn, n = 2) { let last; for (let i = 0; i < n; i++) { try { return await fn() } catch (e) { last = e; await new Promise(r => setTimeout(r, 600 * (i + 1))) } } throw last }
// 2.8.2: fxtwitter answered 404 from some machines; try it, then vxtwitter, each with a retry.
export async function xProfile(h, f) {
  const errs = []
  try { const p = await retry(() => xProfileFx(h, f)); if (p) return p } catch (e) { errs.push('fxtwitter ' + e.message) }
  try { const p = vxUser(await retry(() => getJson('https://api.vxtwitter.com/' + encodeURIComponent(h), f, 9000, APP_UA))); if (p) return p } catch (e) { errs.push('vxtwitter ' + e.message) }
  throw new Error(errs.join(', ') || 'not found')
}
async function xProfileFx(h, f) {
  const j = await getJson('https://api.fxtwitter.com/' + encodeURIComponent(h), f, 9000, APP_UA); const u = j && j.user; if (!u) return null
  return { handle: u.screen_name, name: u.name, bio: u.description, followers: u.followers, following: u.following, posts: u.tweets, likes: u.likes, joined: u.joined, verified: !!(u.verification ? u.verification.verified : u.verified), location: u.location || '', website: (u.website && u.website.url) || '' }
}
export function parseSyndication(html) {
  const m = String(html || '').match(/<script id="__NEXT_DATA__" type="application\/json">([\s\S]*?)<\/script>/); if (!m) return []
  try { const d = JSON.parse(m[1]); const e = (((d.props || {}).pageProps || {}).timeline || {}).entries || []; return e.map(x => x.content && x.content.tweet).filter(Boolean).slice(0, 10).map(t => ({ date: t.created_at, text: String(t.full_text || t.text || '').slice(0, 400) })) } catch { return [] }
}
export async function xPosts(h, f) { try { return parseSyndication(await getText('https://syndication.twitter.com/srv/timeline-profile/screen-name/' + encodeURIComponent(h), f)) } catch { return [] } }
function pageText(html) { return String(html || '').replace(/<script[\s\S]*?<\/script>|<style[\s\S]*?<\/style>/gi, ' ').replace(/<[^>]+>/g, ' ').replace(/&nbsp;|&amp;/g, ' ').replace(/\s+/g, ' ').trim() }
export function tickers(q) { return [...new Set((String(q || '').toUpperCase().match(/\$?[A-Z][A-Z.]{0,5}/g) || []).map(x => x.replace(/^\$/, '')))].slice(0, 6) }
export function parseYahoo(j, t) { const r = j && j.chart && j.chart.result && j.chart.result[0]; const m = r && r.meta; if (!m || !m.regularMarketPrice) return null; const prev = m.chartPreviousClose || m.previousClose || 0; const ch = prev ? ((m.regularMarketPrice - prev) / prev * 100).toFixed(2) : '?'; return { name: String(m.longName || m.shortName || ''), title: t + ' quote (Yahoo Finance)', where: 'https://finance.yahoo.com/quote/' + t, text: t + ' ' + m.regularMarketPrice + ' ' + (m.currency || 'USD') + ', previous close ' + prev + ', change ' + ch + '%, as of ' + new Date((m.regularMarketTime || 0) * 1000).toISOString() + ', day range ' + (m.regularMarketDayLow || '?') + '-' + (m.regularMarketDayHigh || '?') } }
export async function stockQuote(t, f) {
  for (const host of ['query1', 'query2']) { try { const q = parseYahoo(await getJson('https://' + host + '.finance.yahoo.com/v8/finance/chart/' + encodeURIComponent(t) + '?range=1d&interval=1d', f), t); if (q) return q } catch {} }
  try { const csv = await getText('https://stooq.com/q/l/?s=' + encodeURIComponent(t.toLowerCase() + (t.includes('.') ? '' : '.us')) + '&f=sd2t2ohlcv&h&e=csv', f); const row = csv.trim().split('\n')[1] || ''; if (row && !/N\/D/.test(row)) return { title: t + ' quote (Stooq: symbol,date,time,open,high,low,close,volume)', where: 'https://stooq.com/q/?s=' + t.toLowerCase(), text: row } } catch {}
  return null
}
// 2.8.3: a stock ticker that is also a coin symbol (BTC, ETH, SOL...) is a fund or company here, not the coin
export function coinNote(t, name) { return t + ' here is ' + (name ? 'the stock/fund quote for ' + name : 'a stock or fund ticker') + ', not the coin. For the coin, use Crypto Watch.' }
export const COINS = { btc: 'bitcoin', xbt: 'bitcoin', eth: 'ethereum', sol: 'solana', xrp: 'ripple', doge: 'dogecoin', ada: 'cardano', bnb: 'binancecoin', ltc: 'litecoin', dot: 'polkadot', avax: 'avalanche-2', link: 'chainlink', trx: 'tron', shib: 'shiba-inu', matic: 'matic-network', pol: 'polygon-ecosystem-token', usdt: 'tether', usdc: 'usd-coin', xlm: 'stellar', bch: 'bitcoin-cash', ton: 'the-open-network', xmr: 'monero', atom: 'cosmos', pepe: 'pepe', sui: 'sui' }
export function coinQuery(c) { return String(c || '').trim().replace(/^\$+/, '').toLowerCase() }
export function bestCoin(search, sym) {   // 2.8.2: exact symbol or id, then the biggest market cap (lowest rank)
  const coins = (search && search.coins) || []; const s = coinQuery(sym)
  const exact = coins.filter(c => String(c.symbol || '').toLowerCase() === s || String(c.id || '').toLowerCase() === s || String(c.name || '').toLowerCase() === s)
  const pool = exact.length ? exact : coins
  return pool.slice().sort((a, b) => (a.market_cap_rank || 1e9) - (b.market_cap_rank || 1e9))[0] || null
}
export async function coinPrice(c, f) {
  const s = coinQuery(c); let id = COINS[s] || ''
  try { if (!id) { const b = bestCoin(await getJson('https://api.coingecko.com/api/v3/search?query=' + encodeURIComponent(s), f), s); id = b && b.id }
    if (!id) return null
    const p = await getJson('https://api.coingecko.com/api/v3/simple/price?ids=' + id + '&vs_currencies=usd&include_24hr_change=true&include_market_cap=true&include_last_updated_at=true', f)
    return p[id] ? { title: id + ' price (CoinGecko)', where: 'https://www.coingecko.com/en/coins/' + id, text: JSON.stringify(p[id]), id } : null } catch { return null }
}
export async function gather(bot, input, { fetchImpl = fetch, onStep = null, signal = null } = {}) {
  const f = stepFetch(fetchImpl, onStep, signal), src = [], notes = []; const q = String(input || '').trim()
  if (!q) return { sources: [], data: '', reached: false, notes: ['nothing to check was given'] }
  if (bot === 'Scam Hunter') {
    const h = xHandle(q)
    if (h) {
      try { const p = await xProfile(h, f); if (p) src.push({ title: 'X profile @' + p.handle, where: 'https://x.com/' + p.handle, text: JSON.stringify(p) }); else notes.push('X profile not found') } catch (e) { notes.push('could not read the X profile (' + e.message + ')') }
      const posts = await xPosts(h, f); if (posts.length) src.push({ title: 'Recent posts by @' + h, where: 'https://x.com/' + h, text: posts.map(p => p.date + ': ' + p.text).join('\n') }); else notes.push('could not read recent posts')
      for (const r of await ddg('"' + h + '" scam OR fake OR impersonator', f)) src.push(r)
    } else if (/^https?:\/\//i.test(q)) {
      try { const t = pageText(await getText(q, f)).slice(0, 2500); if (t) src.push({ title: 'The page itself', where: q, text: t }) } catch (e) { notes.push('could not open the link (' + e.message + ')') }
      try { const host = new URL(q).hostname; for (const r of await ddg('"' + host + '" scam reviews', f)) src.push(r) } catch {}
    } else {
      src.push({ title: 'The message you pasted', where: 'pasted', text: q.slice(0, 4000), local: true })
      const urls = q.match(/https?:\/\/[^\s]+/g) || []; for (const u of urls.slice(0, 2)) { try { for (const r of await ddg('"' + new URL(u).hostname + '" scam', f)) src.push(r) } catch {} }
    }
  } else if (bot === 'Local News') {
    for (const r of await news(q, f)) src.push(r)
    if (!src.length) for (const r of await ddg(q + ' local news this week', f)) src.push(r)
  } else if (bot === 'Stock Tracker') {
    for (const t of tickers(q)) {
      const qt = await stockQuote(t, f); if (qt) src.push(qt); else notes.push('no quote for ' + t)
      if (qt && COINS[t.toLowerCase()]) { const note = coinNote(t, qt.name); notes.push(note); src.push({ title: 'Note about ' + t, where: 'AIME', text: note, local: true }); const cp = await coinPrice(t, f); if (cp) src.push(cp) }
      for (const r of (await ddg(t + ' stock news', f)).slice(0, 3)) src.push(r)
    }
  } else if (bot === 'Crypto Watch') {
    for (const c of q.split(/[\s,]+/).filter(Boolean).slice(0, 5)) {
      const p = await coinPrice(c, f); if (p) src.push(p); else notes.push('no price for ' + c)
      for (const r of (await ddg(coinQuery(c) + ' crypto news', f)).slice(0, 3)) src.push(r)
    }
  } else {   // 2.8.2: your own bots with "check the web first"
    for (const r of await ddg(q, f)) src.push(r)
  }
  const web = src.filter(s => !s.local)
  return { sources: src, reached: web.length > 0, data: src.map((s, i) => '[' + (i + 1) + '] ' + s.title + ' (' + s.where + ')\n' + s.text).join('\n\n'), notes }
}
const TINY = /(?:^|[:\/-])(?:0\.5b|1b|1\.5b|2b|3b|135m|360m)(?:$|[-_])|llama3\.2(?::latest)?$|smollm|tinyllama|minilm|embed|nomic/i
// 2.8.2: biggest model that fits the GPU first (fast and reliable), then the rest by size; callers try them in order.
export function rankBotModels(models, { vramGB = 0, ramGB = 0, allowTiny = false } = {}) {
  const usable = (models || []).filter(m => !/minilm|embed|nomic/i.test(m.name) && (allowTiny || (!TINY.test(m.name) && !(m.sizeGB && m.sizeGB < 2.6))))
  const fitsGpu = m => vramGB && m.sizeGB && m.sizeGB * 1.1 + 0.8 <= vramGB, fitsAll = m => !m.sizeGB || m.sizeGB * 1.1 + 1.5 <= vramGB + ramGB
  const a = usable.filter(fitsGpu).sort((x, y) => y.sizeGB - x.sizeGB), b = usable.filter(m => !fitsGpu(m) && fitsAll(m)).sort((x, y) => x.sizeGB - y.sizeGB)
  return [...a, ...b].map(m => m.name)
}
export function pickBotModel(models, freeGB = 0) {
  const ok = (models || []).filter(m => !TINY.test(m.name) && !(m.sizeGB && m.sizeGB < 2.6) && (!freeGB || !m.sizeGB || m.sizeGB * 1.1 + 1.5 <= freeGB))
  ok.sort((a, b) => (b.sizeGB || 0) - (a.sizeGB || 0)); return ok[0] ? ok[0].name : ''
}
export function accountAge(joined, now = new Date()) { const d = new Date(joined); if (isNaN(d)) return ''; const m = Math.floor((now - d) / (30.44 * 864e5)); return m < 0 ? '' : (m >= 24 ? Math.floor(m / 12) + ' years' : m + ' months') }
export function botPrompt(bot, input, g, now = new Date()) {
  const ages = [...String(g.data || '').matchAll(/"joined":"([^"]+)"/g)].map(m => accountAge(m[1], now)).filter(Boolean)
  return 'Today is ' + now.toDateString() + '. ' + (ages.length ? 'The X account is about ' + ages[0] + ' old (dates before today are in the past, not the future). ' : '') + 'You are ' + bot + ' inside AIME. Use ONLY the data below, fetched just now. Do not use memory or guesses. ' +
    (bot === 'Scam Hunter' ? 'Being new, following many accounts, or having few posts is NOT by itself a scam sign; ordinary personal details (veteran, parent, hobbies, a location) are normal. Only call something a likely scam when the data shows real scam signs (asking for money or crypto, fake giveaways, impersonating someone, phishing links, reports of scams). ' : '') +
    (bot === 'Scam Hunter' ? 'List the real warning signs you can SEE in the data (or say there are none). Give a verdict of likely scam / unclear / looks fine ONLY if the data supports it; if the data is thin, say "unclear: not enough data". A real person with an ordinary profile and normal posts is "looks fine". ' : 'Say plainly what the data shows and how old it is. Not financial advice. ') +
    'Cite sources by their [number]. If something could not be checked, say "I couldn\'t check that".\n\nWhat to look at: ' + input + '\n\nData:\n' + g.data + (g.notes.length ? '\n\nCould not check: ' + g.notes.join('; ') : '')
}
export const NO_DATA = 'I couldn\'t reach the web, so I couldn\'t check this. No verdict: I won\'t guess.'

// ---------------- A3 Hugging Face file list
// 2.9.3: curated Unfiltered rows use owner/name:QUANT — strip the tag before any HF API call.
export function hfRepoBase(repo) {
  let s = String(repo || '').trim()
  s = s.replace(/^(?:https?:\/\/huggingface\.co\/|hf\.co\/)/i, '').replace(/\/+$/, '')
  const m = s.match(/^([\w.-]+\/[\w.-]+?)(?::[\w.+-]+)?$/)
  return m ? m[1] : s
}
export function hfPreferQuant(repo) {
  const s = String(repo || '').trim().replace(/^(?:https?:\/\/huggingface\.co\/|hf\.co\/)/i, '')
  const m = s.match(/^[\w.-]+\/[\w.-]+?:([\w.+-]+)$/)
  return m ? m[1] : ''
}
export function hfRepoOk(repo) {
  const id = hfRepoBase(repo)
  return /^[\w.-]+\/[\w.-]+$/.test(id) && !id.split('/').some(s => /^\.+$/.test(s))
}
export function hfTreeUrl(repo) {
  const id = hfRepoBase(repo)
  if (!hfRepoOk(id)) throw new Error('give a Hugging Face repo like owner/name')
  return 'https://huggingface.co/api/models/' + id + '/tree/main?recursive=true'
}
export function parseHfTree(list, { includeMmproj = false } = {}) {
  const out = []
  for (const e of Array.isArray(list) ? list : []) {
    if (e.type !== 'file' || !/\.gguf$/i.test(e.path || '')) continue
    const mmproj = /mmproj/i.test(e.path); if (mmproj && !includeMmproj) continue
    const bytes = Number((e.lfs && e.lfs.size) || e.size || 0)
    const q = (String(e.path).split('/').pop().replace(/\.gguf$/i, '').match(/(?:^|[._-])((?:IQ|Q|TQ)\d[A-Za-z0-9_]*|F16|F32|BF16)(?:[._-]|$)/i) || [])[1] || ''
    out.push({ file: e.path, sizeBytes: bytes, sizeGB: +(bytes / 1e9).toFixed(2), quant: q.toUpperCase(), mmproj, split: /-\d{5}-of-\d{5}\.gguf$/i.test(e.path) })
  }
  return out.sort((a, b) => a.sizeBytes - b.sizeBytes)
}

// ---------------- B LAN web chat with a PIN (replaces Open WebUI)
export function hashPin(pin, salt = crypto.randomBytes(16).toString('hex')) { return { salt, hash: crypto.scryptSync(String(pin), salt, 32).toString('hex') } }
export function pinOk(pin) { return /^\d{6,12}$/.test(String(pin || '')) }
export const LAN_PAGE = '<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>AIME</title><style>body{font:16px sans-serif;max-width:760px;margin:auto;padding:12px;background:#0d1117;color:#e6edf3}textarea,input,button{font:inherit;padding:8px;border-radius:6px;border:1px solid #444;background:#161b22;color:#e6edf3}#log div{white-space:pre-wrap;margin:8px 0;padding:8px;border-radius:6px;background:#161b22}#log .u{background:#1f3a5f}</style><h2>AIME</h2><div id=login><p>Enter the PIN shown in AIME (Hardware tab, LAN web chat).</p><input id=pin type=password inputmode=numeric autocomplete=off> <button onclick=login()>Open</button><p id=err></p></div><div id=chat hidden><div id=log></div><textarea id=q rows=3 style=width:100%></textarea><br><button onclick=ask()>Send</button></div><script>let tok="",hist=[];async function login(){const r=await fetch("login",{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify({pin:document.getElementById("pin").value})});const j=await r.json();if(j.token){tok=j.token;document.getElementById("login").hidden=true;document.getElementById("chat").hidden=false}else document.getElementById("err").textContent=j.error||"Wrong PIN"}function add(c,t){const d=document.createElement("div");d.className=c;d.textContent=t;document.getElementById("log").appendChild(d);return d}async function ask(){const q=document.getElementById("q").value.trim();if(!q)return;document.getElementById("q").value="";add("u",q);hist.push({role:"user",content:q});const d=add("a","...");const r=await fetch("chat",{method:"POST",headers:{"content-type":"application/json",authorization:"Bearer "+tok},body:JSON.stringify({messages:hist.slice(-12)})});const j=await r.json();d.textContent=j.reply||j.error||"No answer";if(j.reply)hist.push({role:"assistant",content:j.reply})}<\/script>'
export class LanChat {
  constructor({ dataDir, chatFn, port = 8770 }) { this.file = path.join(dataDir, 'lanchat.json'); this.chatFn = chatFn; this.port = port; this.srv = null; this.sessions = new Map(); this.fails = new Map(); this.startError = ''; this.retries = 0; this.retry = null
    try { this.cfg = JSON.parse(fs.readFileSync(this.file, 'utf8')) } catch (e) { this.cfg = { enabled: false }; if (e.code !== 'ENOENT') { try { fs.copyFileSync(this.file, this.file + '.bad') } catch {} } } }   // 2.8.3: an unreadable file is kept as lanchat.json.bad, never overwritten blind
  status() { return { enabled: !!this.cfg.enabled, running: !!this.srv, port: this.port, hasPin: !!this.cfg.hash, startError: this.startError || '', urls: this.srv ? lanUrls(this.port) : [], firewall: firewallInfo(this.port) } }
  save() { fs.writeFileSync(this.file, JSON.stringify(this.cfg), { mode: 0o600 }) }
  async set({ enabled, pin }) {
    if (pin !== undefined) { if (!pinOk(pin)) throw new Error('the PIN must be 6 to 12 digits'); Object.assign(this.cfg, hashPin(pin)); this.sessions.clear() }
    if (enabled && !this.cfg.hash) throw new Error('set a PIN first')
    this.cfg.enabled = !!enabled; this.save(); if (enabled) await this.start(); else this.stop(); return this.status()
  }
  check(pin) { if (!this.cfg.hash) return false; const h = crypto.scryptSync(String(pin || ''), this.cfg.salt, 32); return crypto.timingSafeEqual(h, Buffer.from(this.cfg.hash, 'hex')) }
  start() {
    if (this.srv || !this.cfg.enabled) return Promise.resolve()
    const sendJ = (res, c, o) => { res.writeHead(c, { 'content-type': 'application/json', 'cache-control': 'no-store', 'x-content-type-options': 'nosniff' }); res.end(JSON.stringify(o)) }
    // 2.8.8: an oversized body settles with null (answered 413, then the socket closes), so no handler is left waiting
    const readBody = req => new Promise(r => { let b = '', done = false; const fin = v => { if (!done) { done = true; r(v) } }; req.on('data', d => { if (done) return; b += d; if (b.length > 2e5) { b = ''; fin(null) } }); req.on('end', () => { if (done) return; try { fin(JSON.parse(b || '{}')) } catch { fin({}) } }); req.on('error', () => fin(null)); req.on('close', () => fin(null)) })
    const tooBig = res => { res.setHeader('connection', 'close'); sendJ(res, 413, { error: 'request too large' }); res.on('finish', () => res.socket && res.socket.destroy()) }
    clearInterval(this.purgeTimer); this.purgeTimer = setInterval(() => this.purge(), 600000); this.purgeTimer.unref?.()
    this.srv = http.createServer(async (req, res) => {
      const ip = req.socket.remoteAddress || '', u = new URL(req.url, 'http://x').pathname
      if (req.method === 'GET' && (u === '/' || u === '/index.html')) { res.writeHead(200, { 'content-type': 'text/html; charset=utf-8', 'x-frame-options': 'DENY', 'content-security-policy': "default-src 'self' 'unsafe-inline'" }); return res.end(LAN_PAGE) }
      if (req.method === 'POST' && u === '/login') {
        const f = this.fails.get(ip) || { n: 0, until: 0 }; if (f.until > Date.now()) return sendJ(res, 429, { error: 'Too many wrong PINs. Wait 5 minutes.' })
        const b = await readBody(req); if (b === null) return tooBig(res); if (!this.check(b.pin)) { f.n++; if (f.n >= 5) { f.until = Date.now() + 300000; f.n = 0 } this.fails.set(ip, f); return sendJ(res, 401, { error: 'Wrong PIN' }) }
        this.fails.delete(ip); const t = crypto.randomBytes(24).toString('hex'); this.purge(); this.sessions.set(t, Date.now() + 12 * 3600e3); return sendJ(res, 200, { token: t })
      }
      if (req.method === 'POST' && u === '/chat') {
        const t = String(req.headers.authorization || '').replace(/^Bearer /, ''); const exp = this.sessions.get(t); if (!exp || exp < Date.now()) return sendJ(res, 401, { error: 'Log in again' })
        const b = await readBody(req); if (b === null) return tooBig(res); const msgs = (Array.isArray(b.messages) ? b.messages : []).filter(m => m && (m.role === 'user' || m.role === 'assistant')).map(m => ({ role: m.role, content: String(m.content || '').slice(0, 8000) })).slice(-12)
        try { return sendJ(res, 200, { reply: await this.chatFn(msgs) }) } catch (e) { return sendJ(res, 502, { error: 'AIME could not answer: ' + e.message }) }
      }
      sendJ(res, 404, { error: 'not found' })
    })
    // 2.8.3: when AIME restarts, the old copy can still hold the port for a moment. That used to leave LAN chat "off" until the next
    // manual click; now it keeps trying (saved setting stays on) and says why in status().startError.
    return new Promise(ok => {
      const srv = this.srv
      srv.once('error', e => { this.srv = null; this.startError = e.code === 'EADDRINUSE' ? 'port ' + this.port + ' is busy (an older AIME may still be closing); trying again' : String(e.message || e); console.log('LAN web chat could not start: ' + this.startError); this.retries++; if (this.cfg.enabled && this.retries <= 90) { this.retry = setTimeout(() => { this.retry = null; this.start() }, 2000); this.retry.unref?.() } ok() })
      srv.listen(this.port, '0.0.0.0', () => { this.startError = ''; this.retries = 0; ok() })
    })
  }
  // 2.8.8: expired logins are dropped (on each login and every 10 minutes); at most 500 sessions are kept
  purge(now = Date.now()) { for (const [t, e] of this.sessions) if (e < now) this.sessions.delete(t); while (this.sessions.size >= 500) this.sessions.delete(this.sessions.keys().next().value) }
  stop() { clearTimeout(this.retry); this.retry = null; this.startError = ''; this.retries = 0; if (this.srv) { this.srv.close(); this.srv = null } this.sessions.clear() }
}
// 2.8.3: the one-time firewall line a phone needs (ufw). ufw: 'active' | 'inactive' | 'unknown' (unknown = could not ask the host)
export function ipv4Cidr(address, netmask) {
  const a = address.split('.').map(Number), m = netmask.split('.').map(Number); if (a.length !== 4 || m.length !== 4 || a.concat(m).some(n => !(n >= 0 && n <= 255))) return ''
  const bits = m.map(n => n.toString(2).padStart(8, '0')).join('').split('1').length - 1
  return a.map((n, i) => n & m[i]).join('.') + '/' + bits
}
export function lanSubnets(ifaces = os.networkInterfaces()) {
  const out = []
  for (const l of Object.values(ifaces)) for (const a of l || []) if (a.family === 'IPv4' && !a.internal && a.netmask) { const c = ipv4Cidr(a.address, a.netmask); if (c && !out.includes(c) && /^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)/.test(c)) out.push(c) }
  const home = out.filter(c => !c.startsWith('172.')); return home.length ? home : out   // Docker bridges are 172.x; a home network is usually 192.168 or 10
}
export function ufwLine(subnet, port) { return 'sudo ufw allow from ' + subnet + ' to any port ' + port + ' proto tcp' }
let _ufw = { at: 0, v: 'unknown' }
export function ufwState() {
  if (Date.now() - _ufw.at < 60000) return _ufw.v
  let v = 'unknown'; try { const r = hostRun('systemctl', ['is-active', 'ufw'], { timeout: 4000 }); const o = r.out.trim(); v = o === 'active' ? 'active' : (o === 'inactive' || o === 'unknown' || /could not be found|not-found/.test(r.err) ? 'inactive' : 'unknown') } catch {}
  _ufw = { at: Date.now(), v }; return v
}
export function firewallInfo(port) { const subnets = lanSubnets(); return { ufw: ufwState(), subnets, lines: subnets.map(s => ufwLine(s, port)) } }
export function lanUrls(port) { const out = []; for (const l of Object.values(os.networkInterfaces())) for (const a of l || []) if (a.family === 'IPv4' && !a.internal) out.push('http://' + a.address + ':' + port + '/'); return out }

// ---------------- host commands (Flatpak: flatpak-spawn --host; never root)
export function hostRun(cmd, args = [], { timeout = 20000 } = {}) {
  const fp = process.env.AIME_FLATPAK === '1'
  const r = spawnSync(fp ? 'flatpak-spawn' : cmd, fp ? ['--host', cmd, ...args] : args, { encoding: 'utf8', timeout, maxBuffer: 4e6 })
  return { ok: r.status === 0, code: r.status, out: String(r.stdout || '').slice(0, 20000), err: String(r.stderr || r.error?.message || '').slice(0, 4000) }
}
// 2.9.5: non-blocking host command. hostRun() uses spawnSync, which freezes the whole server (status polls, SSE
// keepalives) for as long as the command runs; the GUI then saw "not reachable" and restarted the server.
export function hostRunAsync(cmd, args = [], { timeout = 20000 } = {}) {
  return new Promise(resolve => {
    const fp = process.env.AIME_FLATPAK === '1'
    let out = '', err = '', settled = false, timedOut = false, p = null, killer = null, timer = null
    const finish = code => {
      if (settled) return; settled = true; clearTimeout(timer); if (killer) clearTimeout(killer)
      if (timedOut) err += (err ? '\n' : '') + 'timed out after ' + Math.round(timeout / 1000) + 's'
      resolve({ ok: code === 0, code, out: out.slice(0, 20000), err: err.slice(0, 4000) })
    }
    try { p = spawn(fp ? 'flatpak-spawn' : cmd, fp ? ['--host', cmd, ...args] : args, { stdio: ['ignore', 'pipe', 'pipe'] }) } catch (e) { err = String((e && e.message) || e); return finish(-1) }
    timer = setTimeout(() => { timedOut = true; try { p.kill('SIGTERM') } catch { /* gone */ } killer = setTimeout(() => { try { p.kill('SIGKILL') } catch { /* gone */ } }, 3000); if (killer.unref) killer.unref() }, timeout)
    p.stdout.on('data', d => { if (out.length < 4e6) out += d })
    p.stderr.on('data', d => { if (err.length < 1e5) err += d })
    p.on('error', e => { err += String((e && e.message) || e); finish(-1) })
    p.on('close', code => finish(code))
  })
}
export function hostHas(cmd) { return hostRun('sh', ['-c', 'command -v ' + cmd.replace(/[^\w.+-]/g, '')], { timeout: 5000 }).ok }

// ---------------- B Hardware: boards
export const BOARDS = { '2341': 'Arduino', '2a03': 'Arduino', '1a86:7523': 'CH340 USB serial (Arduino clone / ESP)', '1a86:55d4': 'CH9102 USB serial (ESP32)', '10c4:ea60': 'CP210x USB serial (ESP32/ESP8266)', '0403:6001': 'FTDI USB serial', '303a': 'Espressif ESP32-S2/S3/C3 (native USB)', '239a': 'Adafruit board', '2e8a': 'Raspberry Pi Pico (RP2040)' }
export function boardFor(vid, pid) { vid = String(vid || '').toLowerCase(); pid = String(pid || '').toLowerCase(); return BOARDS[vid + ':' + pid] || BOARDS[vid] || '' }
export function listBoards(root = '/sys/bus/usb/devices') {
  const out = []; let ds = []; try { ds = fs.readdirSync(root) } catch { return out }
  for (const d of ds) { const r = n => { try { return fs.readFileSync(path.join(root, d, n), 'utf8').trim() } catch { return '' } }; const v = r('idVendor'), p = r('idProduct'); if (!v) continue; const kind = boardFor(v, p); if (kind) out.push({ usb: v + ':' + p, kind, product: r('product'), maker: r('manufacturer'), esp: /esp|cp210|ch9102|ch340|espressif/i.test(kind), avr: /arduino|ch340|ftdi/i.test(kind) }) }
  return out
}
export const TOOLS = [
  { id: 'arduino-cli', name: 'arduino-cli', check: 'arduino-cli', install: 'mkdir -p ~/.local/bin && curl -fsSL https://downloads.arduino.cc/arduino-cli/arduino-cli_latest_Linux_ARCH.tar.gz | tar -xz -C ~/.local/bin arduino-cli' },
  { id: 'platformio', name: 'PlatformIO', check: 'pio', install: 'pipx install platformio' },
  { id: 'esptool', name: 'esptool', check: 'esptool.py', install: 'pipx install esptool' },
  { id: 'esphome', name: 'ESPHome', check: 'esphome', install: 'pipx install esphome' },
  { id: 'avrdude', name: 'avrdude', check: 'avrdude', manual: 'sudo apt install avrdude' },
  { id: 'tio', name: 'tio serial monitor', check: 'tio', manual: 'sudo apt install tio' },
]
export function toolStatus() { return TOOLS.map(t => ({ id: t.id, name: t.name, installed: hostHas(t.check), canInstall: !!t.install, manual: t.manual || '' })) }
export function installTool(id) {
  const t = TOOLS.find(x => x.id === id); if (!t || !t.install) throw new Error('AIME cannot install that one for you (it needs sudo); run: ' + (t ? t.manual : '?'))
  if (/pipx/.test(t.install) && !hostHas('pipx')) throw new Error('pipx is missing. Run: sudo apt install pipx')
  const arch = process.arch === 'arm64' ? 'ARM64' : '64bit'; return hostRun('bash', ['-lc', t.install.replace('ARCH', arch)], { timeout: 600000 })
}
export function firmwareBackupCmd(board, port, file) {
  if (!/^\/dev\/tty(USB|ACM)\d+$/.test(String(port))) throw new Error('pick a serial port like /dev/ttyUSB0')
  if (board.esp) return ['esptool.py', ['--port', port, 'read_flash', '0', 'ALL', file]]
  return ['avrdude', ['-c', 'arduino', '-p', 'm328p', '-P', port, '-b', '115200', '-U', 'flash:r:' + file + ':i']]
}

// ---------------- B Hardware: GPU live, drive speed, repair checks, compute offer
export function gpuLive() {
  let r = spawnSync('nvidia-smi', ['--query-gpu=name,temperature.gpu,utilization.gpu,memory.used,memory.total,power.draw,fan.speed,clocks.sm', '--format=csv,noheader,nounits'], { encoding: 'utf8', timeout: 5000 })
  if (r.status !== 0) { const h = hostRun('nvidia-smi', ['--query-gpu=name,temperature.gpu,utilization.gpu,memory.used,memory.total,power.draw,fan.speed,clocks.sm', '--format=csv,noheader,nounits'], { timeout: 5000 }); r = { status: h.ok ? 0 : 1, stdout: h.out } }
  if (r.status === 0 && r.stdout.trim()) return r.stdout.trim().split('\n').map(l => { const [name, temp, util, used, total, power, fan, clock] = l.split(',').map(s => s.trim()); return { vendor: 'nvidia', name, tempC: +temp, usePct: +util, memUsedMiB: +used, memTotalMiB: +total, powerW: +power || 0, fanPct: +fan || 0, clockMHz: +clock || 0 } })
  const out = []
  for (const c of (() => { try { return fs.readdirSync('/sys/class/drm').filter(n => /^card\d+$/.test(n)) } catch { return [] } })()) {
    const d = '/sys/class/drm/' + c + '/device'; const rd = n => { try { return fs.readFileSync(path.join(d, n), 'utf8').trim() } catch { return '' } }; const vendor = rd('vendor')
    if (vendor === '0x1002') { let temp = 0; try { const hw = fs.readdirSync(d + '/hwmon')[0]; temp = +fs.readFileSync(d + '/hwmon/' + hw + '/temp1_input', 'utf8') / 1000 } catch {} out.push({ vendor: 'amd', name: 'AMD GPU ' + rd('device'), tempC: temp, usePct: +rd('gpu_busy_percent') || 0, memUsedMiB: Math.round((+rd('mem_info_vram_used') || 0) / 1048576), memTotalMiB: Math.round((+rd('mem_info_vram_total') || 0) / 1048576) }) }
    if (vendor === '0x8086') { let f = ''; try { f = fs.readFileSync('/sys/class/drm/' + c + '/gt_cur_freq_mhz', 'utf8').trim() } catch {} out.push({ vendor: 'intel', name: 'Intel graphics ' + rd('device'), clockMHz: +f || 0 }) }
  }
  return out
}
export function parseDdRate(s) { const m = String(s || '').match(/copied,\s*([\d.]+)\s*s,\s*([\d.]+)\s*([kMG]?B)\/s/); if (!m) return 0; const k = { B: 1e-6, kB: 1e-3, MB: 1, GB: 1000 }[m[3]] || 1; return +(+m[2] * k).toFixed(1) }
export function driveSpeed(dir, mb = 256) {
  const f = path.join(dir, '.aime-speedtest-' + process.pid); fs.accessSync(dir, fs.constants.W_OK)
  try {
    let w = spawnSync('dd', ['if=/dev/zero', 'of=' + f, 'bs=4M', 'count=' + Math.ceil(mb / 4), 'oflag=direct', 'conv=fsync'], { encoding: 'utf8', timeout: 120000 })
    let direct = true; if (w.status !== 0) { direct = false; w = spawnSync('dd', ['if=/dev/zero', 'of=' + f, 'bs=4M', 'count=' + Math.ceil(mb / 4), 'conv=fsync'], { encoding: 'utf8', timeout: 120000 }) }
    const r = spawnSync('dd', ['if=' + f, 'of=/dev/null', 'bs=4M'].concat(direct ? ['iflag=direct'] : []), { encoding: 'utf8', timeout: 120000 })
    const fd = fs.openSync(f, 'r'), buf = Buffer.alloc(4096), size = fs.fstatSync(fd).size, n = 2000, t0 = process.hrtime.bigint()
    for (let i = 0; i < n; i++) fs.readSync(fd, buf, 0, 4096, Math.floor(Math.random() * (size / 4096 - 1)) * 4096)
    const secs = Number(process.hrtime.bigint() - t0) / 1e9; fs.closeSync(fd)
    return { dir, sizeMB: mb, writeMBs: parseDdRate(w.stderr), readMBs: parseDdRate(r.stderr), random4kIOPS: Math.round(n / secs), direct, note: direct ? '' : 'this drive does not allow direct I/O, so numbers include the memory cache' }
  } finally { try { fs.unlinkSync(f) } catch {} }
}
export const REPAIR_CHECKS = [
  ['Drives and file systems', 'lsblk', ['-o', 'NAME,SIZE,FSTYPE,MOUNTPOINT,LABEL']], ['Free space', 'df', ['-h', '-x', 'tmpfs', '-x', 'devtmpfs']],
  ['Failed services', 'systemctl', ['--failed', '--no-legend']], ['Failed user services', 'systemctl', ['--user', '--failed', '--no-legend']],
  ['Errors since boot', 'journalctl', ['-b', '-p', '3', '--no-pager', '-n', '40']], ['Boot entries', 'efibootmgr', []], ['Drive health (needs smartmontools; may need admin)', 'smartctl', ['--scan']],
]
// 2.8.3: Repair mode only makes sense from a live boot (installer or rescue USB), not on an installed system.
export function liveBootFrom(cmdline, runLive) {
  const c = String(cmdline || '')
  if (/(^|\s)(boot=(live|casper)|casper|rd\.live\.image|live-media(=|\s|$)|toram(=|\s|$)|iso-scan\/filename=)/.test(c)) return { live: true, why: 'the boot command line says live boot' }
  if (runLive) return { live: true, why: '/run/live exists' }
  return { live: false, why: 'installed system' }
}
export function liveBoot() {
  let cmd = ''; try { cmd = fs.readFileSync('/proc/cmdline', 'utf8') } catch {}
  let runLive = false; try { runLive = hostRun('test', ['-d', '/run/live'], { timeout: 4000 }).ok } catch {}
  return liveBootFrom(cmd, runLive)
}
export function repairChecks() { return REPAIR_CHECKS.map(([name, cmd, args]) => { const r = hostRun(cmd, args, { timeout: 15000 }); return { name, cmd: cmd + ' ' + args.join(' '), ok: r.ok, out: (r.out || r.err).slice(0, 3000) } }) }
export const REPAIR_TOOLS = ['gparted', 'testdisk', 'boot-repair', 'gnome-disks', 'cyberdeck-boot-repair']
export function computeOffer(gpus, osr = '') {
  const vendor = (gpus.find(g => g.vendor !== 'intel') || gpus[0] || {}).vendor || 'none'; const deb = /debian|ubuntu|cyberdeck/i.test(osr)
  const st = { vendor, nvidiaSmi: hostHas('nvidia-smi'), nvcc: hostHas('nvcc'), rocminfo: hostHas('rocminfo'), vulkan: hostHas('vulkaninfo') }
  const steps = []
  if (vendor === 'nvidia') { if (!st.nvidiaSmi) steps.push(deb ? 'sudo apt install nvidia-driver nvidia-smi' : 'Install the NVIDIA driver from your distro.'); if (!st.nvcc) steps.push(deb ? 'sudo apt install nvidia-cuda-toolkit' : 'Install the CUDA toolkit from your distro or developer.nvidia.com/cuda-downloads') }
  if (vendor === 'amd' && !st.rocminfo) steps.push(deb ? 'sudo apt install rocminfo rocm-smi hipcc libamdhip64-dev' : 'Install ROCm: rocm.docs.amd.com')
  return { ...st, steps, note: 'AIME\'s own engine uses Vulkan and does not need CUDA or ROCm. These are for other GPU tools. AIME never runs sudo; copy each line into a terminal yourself.' }
}

// ---------------- B Library: Gutenberg ebooks, ZIM updates
export function gutenbergOk(u) { try { const x = new URL(u); return x.protocol === 'https:' && /^(www\.)?gutenberg\.org$/.test(x.hostname) && /\.epub[\w.]*$|\/epub\/\d+\//.test(x.pathname) } catch { return false } }
export function parseGutendex(j) { return ((j && j.results) || []).map(b => ({ id: b.id, title: b.title, authors: (b.authors || []).map(a => a.name).join('; '), url: (b.formats || {})['application/epub+zip'] || '', downloads: b.download_count || 0 })).filter(b => b.url && gutenbergOk(b.url)) }
export async function downloadTo(url, dest, { fetchImpl = fetch } = {}) {
  const r = await fetchImpl(url, { headers: UA }); if (!r.ok || !r.body) throw new Error('HTTP ' + r.status)
  const part = dest + '.part'; const out = fs.createWriteStream(part); for await (const c of r.body) out.write(c); await new Promise(ok => out.end(ok)); fs.renameSync(part, dest); return dest
}
export function zimBase(file) { const m = path.basename(String(file)).match(/^(.*)_(\d{4}-\d{2})\.zim$/); return m ? { base: m[1], date: m[2] } : null }
export function zimUpdates(files, catalog) {
  const out = []
  for (const f of files) { const z = zimBase(f); if (!z) continue; const best = (catalog || []).map(c => ({ c, b: zimBase(c.url) })).filter(x => x.b && x.b.base === z.base && x.b.date > z.date).sort((a, b) => b.b.date.localeCompare(a.b.date))[0]; if (best) out.push({ file: f, have: z.date, newer: best.b.date, url: best.c.url, sizeBytes: best.c.sizeBytes }) }
  return out
}

// ---------------- B Ask Cyberdeck (manual + man pages)
export const MANUAL_DIRS = ['/run/host/usr/share/doc/cyberdeck-os', '/run/host/usr/share/cyberdeck', '/usr/share/doc/cyberdeck-os', '/usr/share/cyberdeck', path.join(os.homedir(), '.local/share/cyberdeck/manual'), '/app/share/aime/manual']
export function manualFiles(dirs = MANUAL_DIRS, max = 3000) {
  const out = []; const walk = (d, depth) => { if (depth > 4 || out.length > max) return; let es = []; try { es = fs.readdirSync(d, { withFileTypes: true }) } catch { return } for (const e of es) { const p = path.join(d, e.name); if (e.isDirectory()) walk(p, depth + 1); else if (/\.(md|txt|html?|gz)$|^(README|changelog)/i.test(e.name) && !/copyright/i.test(e.name)) out.push(p) } }
  for (const d of dirs) walk(d, 0); return out
}
function fileText(p) { try { let b = fs.readFileSync(p); if (/\.gz$/.test(p)) b = zlib.gunzipSync(b); let t = b.toString('utf8'); if (/\.html?$/.test(p.replace(/\.gz$/, ''))) t = pageText(t); return t.replace(/^\.\\".*$/gm, '').replace(/^\.[A-Z]{1,2} ?/gm, '').replace(/\\f[BIRP]/g, '').slice(0, 200000) } catch { return '' } }
export function searchManual(q, { files = manualFiles(), manRoot = fs.existsSync('/run/host/usr/share/man') ? '/run/host/usr/share/man' : '/usr/share/man', limit = 6 } = {}) {
  const words = String(q || '').toLowerCase().match(/[a-z0-9][a-z0-9.+-]{2,}/g) || []; if (!words.length) return []
  const cands = [...files]
  for (const sec of ['man1', 'man8']) { try { for (const n of fs.readdirSync(path.join(manRoot, sec))) if (words.includes(n.split('.')[0].toLowerCase())) cands.push(path.join(manRoot, sec, n)) } catch {} }
  const hits = []
  for (const f of cands) { const t = fileText(f); if (!t) continue; const lt = t.toLowerCase(); let s = 0; for (const w of words) { let i = -1, c = 0; while ((i = lt.indexOf(w, i + 1)) >= 0 && c < 20) c++; s += c ? 1 + Math.log(1 + c) : 0 } if (s > 0) { const w0 = words.find(w => lt.includes(w)); const i = Math.max(0, lt.indexOf(w0) - 300); hits.push({ file: f.replace(/^\/run\/host/, ''), score: s + (path.basename(f).toLowerCase().includes(w0) ? 2 : 0), text: t.slice(i, i + 1500).replace(/\s+/g, ' ') }) } }
  return hits.sort((a, b) => b.score - a.score).slice(0, limit)
}

// ---------------- B MOBI / AZW3 (PalmDOC or no compression; DRM books can't be read)
export function palmdoc(src) {
  const out = []; let i = 0
  while (i < src.length) { const c = src[i++]
    if (c === 0 || (c >= 9 && c <= 0x7f)) out.push(c)
    else if (c <= 8) { for (let k = 0; k < c && i < src.length; k++) out.push(src[i++]) }
    else if (c >= 0xc0) { out.push(32, c ^ 0x80) }
    else { const n = ((c << 8) | src[i++]) & 0x3fff; const dist = n >> 3, len = (n & 7) + 3; for (let k = 0; k < len; k++) out.push(out[out.length - dist]) } }
  return Buffer.from(out)
}
function trailing(rec, flags) {
  let end = rec.length
  for (let b = 15; b >= 1; b--) if (flags & (1 << b)) { let size = 0, shift = 0; for (let k = 1; k <= 4 && end - k >= 0; k++) { const v = rec[end - k]; size |= (v & 0x7f) << shift; shift += 7; if (v & 0x80) break } end -= Math.min(size, end) }
  if (flags & 1) end -= (rec[end - 1] & 3) + 1
  return rec.subarray(0, Math.max(0, end))
}
export function mobiText(file) {
  const b = fs.readFileSync(file); const n = b.readUInt16BE(76); const off = i => b.readUInt32BE(78 + i * 8)
  const r0 = b.subarray(off(0), off(1)); const comp = r0.readUInt16BE(0), count = r0.readUInt16BE(8), enc = r0.readUInt16BE(12)
  if (enc !== 0) throw new Error('this book has DRM, so it can\'t be opened')
  if (comp === 17480) throw new Error('this book uses Amazon HUFF compression, which AIME can\'t read yet. Convert it to EPUB with Calibre.')
  let flags = 0, codec = 'utf-8', title = ''
  if (r0.toString('latin1', 16, 20) === 'MOBI') { const hl = r0.readUInt32BE(20); if (r0.readUInt32BE(28) === 1252) codec = 'latin1'; if (hl >= 0xe4 && r0.length >= 16 + 0xf4) flags = r0.readUInt16BE(16 + 0xf2); try { const to = r0.readUInt32BE(16 + 0x44), tl = r0.readUInt32BE(16 + 0x48); title = r0.toString(codec === 'latin1' ? 'latin1' : 'utf8', to, to + tl) } catch {} }
  const parts = []; for (let i = 1; i <= count && i < n; i++) { const rec = trailing(b.subarray(off(i), i + 1 < n ? off(i + 1) : b.length), flags); parts.push(comp === 2 ? palmdoc(rec) : rec) }
  const html = Buffer.concat(parts).toString(codec === 'latin1' ? 'latin1' : 'utf8')
  return { title, html: html.replace(/<script[\s\S]*?<\/script>/gi, '').replace(/<img[^>]*>/gi, '').replace(/<mbp:pagebreak\s*\/?>/gi, '<hr>'), text: pageText(html) }
}

// ---------------- 2.8.2 your own bots (saved in the chosen save folder)
export const STARTER_NAMES = ['X Drafts', 'Scam Hunter', 'Local News', 'Stock Tracker', 'Crypto Watch']
export function botsFile(dataDir, paths) { return paths && paths.base ? path.join(paths.base, 'Bots', 'bots.json') : path.join(dataDir, 'bots.json') }
export function loadBots(file) { try { const j = JSON.parse(fs.readFileSync(file, 'utf8')); return Array.isArray(j) ? j.filter(b => b && b.id && b.name) : [] } catch { return [] } }
export function cleanBot(b) {
  const name = String(b.name || '').trim().slice(0, 60); if (!name) throw new Error('give the bot a name')
  if (STARTER_NAMES.some(n => n.toLowerCase() === name.toLowerCase())) throw new Error('that name belongs to a starter bot')
  return { id: /^[\w-]{6,40}$/.test(String(b.id || '')) ? String(b.id) : crypto.randomBytes(8).toString('hex'), name, description: String(b.description || '').slice(0, 300), prompt: String(b.prompt || '').slice(0, 6000), web: b.web === true, model: String(b.model || '').slice(0, 120) }
}
export function saveBot(file, b) {
  const bot = cleanBot(b); const list = loadBots(file); const i = list.findIndex(x => x.id === bot.id)
  if (list.some(x => x.id !== bot.id && x.name.toLowerCase() === bot.name.toLowerCase())) throw new Error('you already have a bot with that name')
  if (i >= 0) list[i] = { ...list[i], ...bot, updated: new Date().toISOString() }; else list.push({ ...bot, created: new Date().toISOString() })
  fs.mkdirSync(path.dirname(file), { recursive: true }); fs.writeFileSync(file, JSON.stringify(list, null, 1)); return bot
}
export function deleteBot(file, id) { const list = loadBots(file); const out = list.filter(x => x.id !== id); if (out.length === list.length) throw new Error('no such bot (starter bots cannot be deleted)'); fs.writeFileSync(file, JSON.stringify(out, null, 1)); return true }
export function customPrompt(bot, input, g) {
  return (bot.prompt || ('You are ' + bot.name + '.')) + (g ? '\n\nUse ONLY the data below, fetched just now, for facts. Cite sources by [number]. If it does not answer something, say "I couldn\'t check that".\n\nData:\n' + g.data + (g.notes.length ? '\nCould not check: ' + g.notes.join('; ') : '') : '') + '\n\nRequest: ' + input
}


// ---------------------------------------------------------------- 2.8.4: live bot progress, Cancel, and the Team (planner, workers, reviewer)
// Plain words for each web call a bot makes, so the Bots tab can show what it is doing right now.
export function stepText(url) {
  let h = '', path = ''; try { const u = new URL(url); h = u.hostname; path = u.pathname } catch { return 'Fetching…' }
  if (/fxtwitter|vxtwitter|fixupx/.test(h)) return 'Fetching the X profile…'
  if (/syndication\.twitter/.test(h)) return 'Reading recent X posts…'
  if (/duckduckgo/.test(h)) return 'Searching the web…'
  if (/news\.google/.test(h)) return 'Reading Google News…'
  if (/stooq|yahoo/.test(h)) return 'Getting the stock quote…'
  if (/coingecko/.test(h)) return /search/.test(path) ? 'Looking up the coin…' : 'Getting the coin price…'
  return 'Reading ' + h + '…'
}
// Wraps fetch: reports each step and stops at once when the run is cancelled.
export function stepFetch(fetchImpl = fetch, onStep = null, signal = null) {
  if (!onStep && !signal) return fetchImpl
  return (url, opts = {}) => {
    if (signal && signal.aborted) return Promise.reject(new Error('cancelled'))
    try { onStep && onStep(stepText(url)) } catch {}
    const sigs = [opts.signal, signal].filter(Boolean)
    return fetchImpl(url, sigs.length ? { ...opts, signal: sigs.length > 1 ? AbortSignal.any(sigs) : sigs[0] } : opts)
  }
}
// Running bots: steps, elapsed time and Cancel. Finished runs are kept 10 minutes so the last poll still sees them.
export class BotRuns {
  constructor({ now = () => Date.now(), keepMs = 600000 } = {}) { this.now = now; this.keepMs = keepMs; this.runs = new Map() }
  static okId(id) { return typeof id === 'string' && /^[A-Za-z0-9_-]{6,64}$/.test(id) }
  start(id, bot) {
    this.sweep(); if (!BotRuns.okId(id)) id = 'run-' + this.now().toString(36) + '-' + Math.random().toString(36).slice(2, 8)
    const old = this.runs.get(id); if (old && old.state === 'running') old.ctl.abort()
    const run = { id, bot: String(bot || ''), started: this.now(), ended: 0, state: 'running', steps: [], ctl: new AbortController() }
    this.runs.set(id, run); this.step(id, 'Starting…'); return run
  }
  step(id, text) { const r = this.runs.get(id); if (!r || r.state !== 'running') return; const last = r.steps[r.steps.length - 1]; if (last && last.text === text) return; r.steps.push({ at: this.now() - r.started, text: String(text).slice(0, 200) }); if (r.steps.length > 40) r.steps.splice(1, r.steps.length - 40) }
  finish(id, state = 'done') { const r = this.runs.get(id); if (!r || r.state !== 'running') return; r.state = r.ctl.signal.aborted ? 'cancelled' : state; r.ended = this.now() }
  cancel(id) { const r = this.runs.get(id); if (!r) return false; if (r.state === 'running') { r.steps.push({ at: this.now() - r.started, text: 'Cancelling…' }); r.ctl.abort() } return true }
  status(id) {
    const r = this.runs.get(id); if (!r) return null
    const end = r.ended || this.now(); const steps = r.steps.map(s => ({ ...s }))
    return { id: r.id, bot: r.bot, state: r.state, elapsedMs: end - r.started, step: steps.length ? steps[steps.length - 1].text : '', steps }
  }
  sweep() { const t = this.now(); for (const [k, r] of this.runs) if (r.state !== 'running' && t - r.ended > this.keepMs) this.runs.delete(k) }
}
export const CANCELLED = 'Cancelled. Nothing more was fetched or asked.'

// Team: a planner splits the task into steps, a worker does each step, a reviewer checks the work and writes the final answer.
// chat(messages, role) -> text. Only plain chat: workers do not run commands or touch files.
export function parsePlan(text, max = 5) {
  const t = String(text || '')
  const m = t.match(/\[[\s\S]*\]/)
  if (m) { try { const a = JSON.parse(m[0]); if (Array.isArray(a)) { const out = a.map(x => typeof x === 'string' ? x : (x && (x.step || x.task || x.title)) || '').map(x => String(x).trim()).filter(Boolean); if (out.length) return out.slice(0, max) } } catch {} }
  const lines = t.split(/\n/).map(l => l.replace(/^\s*(?:\d+[.)]|[-*•]|step\s*\d+:?)\s*/i, '').trim()).filter(l => l && l.length > 3 && !/^(here|plan|steps?)\b.*:$/i.test(l))
  return lines.slice(0, max)
}
export async function runTeam(task, { chat, onStep = () => {}, signal = null, data = '' } = {}) {
  const q = String(task || '').trim(); if (!q) throw new Error('no task given')
  const stop = () => { if (signal && signal.aborted) throw new Error('cancelled') }
  const ctx = data ? '\n\nData found on the web (use it, cite it, do not invent beyond it):\n' + String(data).slice(0, 6000) : ''
  stop(); onStep('Planner: making a plan…')
  const planText = await chat([{ role: 'system', content: 'You are the planner on a small team. Break the task into 2 to 4 short, concrete steps that a helper can do by writing text. Reply with ONLY a JSON array of strings.' }, { role: 'user', content: 'Task: ' + q + ctx }], 'planner')
  let plan = parsePlan(planText, 4); if (!plan.length) plan = [q]
  const results = []
  for (let i = 0; i < plan.length; i++) {
    stop(); onStep('Worker: step ' + (i + 1) + ' of ' + plan.length + ': ' + plan[i].slice(0, 80) + '…')
    const prev = results.map((r, j) => 'Step ' + (j + 1) + ' (' + plan[j] + '):\n' + r).join('\n\n')
    const out = await chat([{ role: 'system', content: 'You are a worker on a small team. Do only the step you are given, plainly and completely. Do not claim you ran commands or visited sites.' }, { role: 'user', content: 'Overall task: ' + q + ctx + '\n\nPlan:\n' + plan.map((s, j) => (j + 1) + '. ' + s).join('\n') + (prev ? '\n\nWork so far:\n' + prev : '') + '\n\nYour step: ' + plan[i] }], 'worker')
    results.push(String(out || '').trim())
  }
  stop(); onStep('Reviewer: checking the work and writing the answer…')
  const review = await chat([{ role: 'system', content: 'You are the reviewer on a small team. Check the work for mistakes, gaps and anything made up. First write "Review:" with a short list of problems found (or "none"). Then write "Answer:" followed by the corrected final answer for the person.' }, { role: 'user', content: 'Task: ' + q + ctx + '\n\n' + plan.map((s, j) => 'Step ' + (j + 1) + ' (' + s + '):\n' + results[j]).join('\n\n') }], 'reviewer')
  const rv = String(review || ''); const k = rv.search(/answer:/i)
  return { plan, results, review: k > 0 ? rv.slice(0, k).replace(/^\s*review:\s*/i, '').trim() : '', answer: (k >= 0 ? rv.slice(k + 7) : rv).trim() || results[results.length - 1] || '' }
}
