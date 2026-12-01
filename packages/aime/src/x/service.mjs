// Loopback-only X accounts. Each account keeps its own token. The token store is encrypted.
import fs from 'node:fs'
import path from 'node:path'
import { CONFIG_DIR } from '../config.mjs'
import { millsToUsd, postAction, priceOf, priceTable, usdToMills } from './costs.mjs'
import { openVault, seal } from './vault.mjs'
import { apiFetch, authorizeUrl, pkce, publicAccount, quoteMills, tokenRequest, b64url } from './api.mjs'
import crypto from 'node:crypto'
import { cleanSettings, freshBrowser, observe, releaseDraft } from './policy.mjs'
import { cleanUser } from './policy.mjs'

export const BROWSER_WARNING = 'Automating the X website is against X rules and can lock the signed-in account. This mode is one account you sign into yourself. AIME stops on a login, a code, a captcha, or a warning. Posts stay drafts until you click Publish, unless you turn auto-post on. The official API is the supported path.'

function fail(status, message) { const e = new Error(message); e.status = status; return e }
const U = '/2/' + 'users'

function normalize(v) {
  v.app = v.app && typeof v.app === 'object' ? v.app : {}
  v.accounts = Array.isArray(v.accounts) ? v.accounts : []
  v.spentMills = Number.isInteger(v.spentMills) && v.spentMills >= 0 ? v.spentMills : 0
  v.capMills = Number.isInteger(v.capMills) && v.capMills >= 0 ? v.capMills : 0
  v.ledger = Array.isArray(v.ledger) ? v.ledger : []
  return v
}

export function createService({ dir = CONFIG_DIR, fetch: fetchImpl, now = () => Date.now(), port = 8765, rng = Math.random } = {}) {
  const pending = new Map()
  const browserFile = path.join(dir, 'x-browser.json')
  const logFile = path.join(dir, 'x-browser-log.jsonl')
  const net = async (url, init = {}) => {
    const ctrl = new AbortController()
    const t = setTimeout(() => ctrl.abort(), 20000)
    try { return await (fetchImpl || globalThis.fetch)(url, { ...init, signal: ctrl.signal }) }
    finally { clearTimeout(t) }
  }
  const load = () => normalize(openVault(dir))
  const save = v => seal(dir, v)
  const secrets = v => [v.app?.clientSecret, ...v.accounts.flatMap(a => [a.accessToken, a.refreshToken]), ...[...pending.values()].map(p => p.verifier)].filter(s => s && String(s).length > 6)
  function redact(message, v) {
    let out = String(message || 'X request failed')
    try { for (const s of secrets(v || load())) out = out.split(s).join('[redacted]') } catch { /* store unreadable */ }
    return out.slice(0, 300)
  }
  function room(v, mills) {
    if (mills < 0) throw fail(400, 'bad cost')
    if (v.spentMills + mills > v.capMills) throw fail(402, `This would cost $${millsToUsd(mills).toFixed(3)}. Cap is $${millsToUsd(v.capMills).toFixed(3)} with $${millsToUsd(v.spentMills).toFixed(3)} already spent.`)
  }
  function charge(v, accountId, action, mills) {
    v.spentMills += mills
    v.ledger.push({ at: new Date(now()).toISOString(), accountId, action, mills })
    if (v.ledger.length > 200) v.ledger.splice(0, v.ledger.length - 200)
  }
  function spendView(v) {
    return {
      capUsd: millsToUsd(v.capMills), spentUsd: millsToUsd(v.spentMills),
      entries: v.ledger.map(e => ({ at: e.at, accountId: e.accountId, action: e.action, usd: millsToUsd(e.mills) })),
    }
  }
  function requireApp(v) {
    if (!v.app.clientId) throw fail(400, 'Save the X app client id first.')
  }
  function findAccount(v, id) {
    const a = v.accounts.find(x => x.id === id)
    if (!a) throw fail(404, 'That account is not connected.')
    return a
  }
  async function ensureFresh(v, a) {
    if (a.expiresAt && a.expiresAt - 60000 > now()) return
    if (!a.refreshToken) throw fail(401, 'This account needs to be connected again.')
    const json = await tokenRequest(net, { clientId: v.app.clientId, clientSecret: v.app.clientSecret, form: { grant_type: 'refresh_token', refresh_token: a.refreshToken } })
    if (!json.access_token) throw fail(401, 'This account needs to be connected again.')
    a.accessToken = json.access_token
    if (json.refresh_token) a.refreshToken = json.refresh_token
    a.expiresAt = now() + (Number(json.expires_in) || 7200) * 1000
    save(v)
  }
  async function lookup(token, nameOrId) {
    if (/^\d+$/.test(String(nameOrId || ''))) return String(nameOrId)
    const name = cleanUser(nameOrId)
    if (!name) throw fail(400, 'Enter a numeric user id or a username.')
    const body = await apiFetch(net, token, 'GET', U + '/by/username/' + name, { query: { 'user.fields': 'id,username' } })
    if (!body.data?.id) throw fail(404, 'X user not found.')
    return body.data.id
  }
  async function begin(kind, body) {
    const v = load()
    requireApp(v)
    const mills = quoteMills(kind, body || {})
    room(v, mills)
    const a = findAccount(v, body.accountId)
    await ensureFresh(v, a)
    const fresh = load()
    const acct = findAccount(fresh, a.id)
    charge(fresh, acct.id, kind, mills)
    save(fresh)
    return { v: fresh, acct, mills }
  }
  function money(v, mills, result) {
    return { result, estimateUsd: millsToUsd(mills), spentUsd: millsToUsd(v.spentMills), capUsd: millsToUsd(v.capMills) }
  }
  function loadBrowser() {
    let raw
    try { raw = JSON.parse(fs.readFileSync(browserFile, 'utf8')) } catch (e) {
      if (e.code === 'ENOENT') return freshBrowser()
      throw fail(500, 'X browser state is corrupt. Refusing to replace it.')
    }
    if (!raw || typeof raw !== 'object' || Array.isArray(raw)) throw fail(500, 'X browser state is corrupt. Refusing to replace it.')
    const base = freshBrowser()
    return { ...base, ...raw, settings: cleanSettings(raw.settings, base.settings), drafts: Array.isArray(raw.drafts) ? raw.drafts : [], queue: Array.isArray(raw.queue) ? raw.queue : [], seen: Array.isArray(raw.seen) ? raw.seen : [] }
  }
  function saveBrowser(s) {
    fs.mkdirSync(dir, { recursive: true })
    fs.writeFileSync(browserFile, JSON.stringify(s), { mode: 0o600 })
    try { fs.chmodSync(browserFile, 0o600) } catch { /* ignore */ }
  }
  function appendLog(entries) {
    if (!entries.length) return
    fs.mkdirSync(dir, { recursive: true })
    const lines = entries.map(e => JSON.stringify({ t: new Date(now()).toISOString(), kind: e.kind, username: e.username || '', score: e.score ?? null, detail: String(e.detail || '').slice(0, 240) }))
    fs.appendFileSync(logFile, lines.join('\n') + '\n')
    try { fs.chmodSync(logFile, 0o600) } catch { /* ignore */ }
    try {
      if (fs.statSync(logFile).size > 200000) {
        const keep = fs.readFileSync(logFile, 'utf8').trim().split('\n').slice(-200)
        fs.writeFileSync(logFile, keep.join('\n') + '\n', { mode: 0o600 })
      }
    } catch { /* the next append still works */ }
  }
  function tailLog() {
    try {
      return fs.readFileSync(logFile, 'utf8').trim().split('\n').slice(-80).filter(Boolean).map(l => { try { return JSON.parse(l) } catch { return null } }).filter(Boolean)
    } catch { return [] }
  }
  function browserView(s) {
    return {
      warning: BROWSER_WARNING,
      phase: s.phase, needsHuman: s.needsHuman, viewsToday: s.viewsToday, blocksToday: s.blocksToday,
      queued: s.queue.length, settings: s.settings,
      drafts: s.drafts.map(d => ({ id: d.id, username: d.username, score: d.score, status: d.status, text: d.text, at: d.at })),
      log: tailLog(),
    }
  }

  return {
    redact: message => redact(message),
    prices: () => priceTable(),
    spend: () => spendView(load()),
    setCap(usd) {
      const mills = usdToMills(usd)
      if (mills == null || mills > 100000000) throw fail(400, 'Set a spend cap in dollars.')
      const v = load(); v.capMills = mills; save(v); return spendView(v)
    },
    app: () => { const v = load(); return { clientId: v.app.clientId || '', hasSecret: !!v.app.clientSecret } },
    setApp(body) {
      const id = String(body?.clientId || '').trim()
      if (!/^[\w.-]{8,200}$/.test(id)) throw fail(400, 'Client id looks wrong.')
      const v = load()
      v.app.clientId = id
      if (body && Object.prototype.hasOwnProperty.call(body, 'clientSecret')) {
        const sec = String(body.clientSecret || '')
        if (sec && (sec.length < 4 || sec.length > 200)) throw fail(400, 'Client secret looks wrong.')
        if (sec) v.app.clientSecret = sec
        else delete v.app.clientSecret
      }
      save(v)
      return { clientId: id, hasSecret: !!v.app.clientSecret }
    },
    accounts: () => load().accounts.map(publicAccount),
    removeAccount(id) {
      const v = load()
      const before = v.accounts.length
      v.accounts = v.accounts.filter(a => a.id !== id)
      if (v.accounts.length === before) throw fail(404, 'That account is not connected.')
      save(v)
      return { ok: true }
    },
    oauthStart(body, listenPort) {
      const v = load()
      requireApp(v)
      room(v, priceOf('user_read', 1))
      const { verifier, challenge } = pkce()
      const state = b64url(crypto.randomBytes(24))
      pending.set(state, { verifier, label: String(body?.label || '').slice(0, 40), exp: now() + 10 * 60 * 1000 })
      const redirectUri = `http://127.0.0.1:${listenPort || port}/api/x/oauth/callback`
      const url = authorizeUrl({ clientId: v.app.clientId, redirectUri, state, challenge })
      if (url.includes(verifier) || (v.app.clientSecret && url.includes(v.app.clientSecret))) throw fail(500, 'refusing to build an authorize URL')
      return { url, redirectUri }
    },
    async oauthCallback(code, state, listenPort) {
      const pend = pending.get(state)
      pending.delete(state)
      if (!pend || pend.exp < now() || !code) return false
      const v = load()
      requireApp(v)
      room(v, priceOf('user_read', 1))
      const redirectUri = `http://127.0.0.1:${listenPort || port}/api/x/oauth/callback`
      const json = await tokenRequest(net, {
        clientId: v.app.clientId, clientSecret: v.app.clientSecret,
        form: { grant_type: 'authorization_code', code, redirect_uri: redirectUri, code_verifier: pend.verifier },
      })
      if (!json.access_token) throw fail(401, 'X did not return a token for this account.')
      const me = await apiFetch(net, json.access_token, 'GET', U + '/me', { query: { 'user.fields': 'id,username,name' } })
      if (!me.data?.id) throw fail(502, 'X did not identify this account.')
      const acct = {
        id: String(me.data.id), username: me.data.username || '', name: me.data.name || '', label: pend.label || '',
        accessToken: json.access_token, refreshToken: json.refresh_token || '',
        expiresAt: now() + (Number(json.expires_in) || 7200) * 1000,
      }
      const cur = load()
      cur.accounts = cur.accounts.filter(a => a.id !== acct.id).concat(acct)
      charge(cur, acct.id, 'connect', priceOf('user_read', 1))
      save(cur)
      return true
    },
    estimate(body) {
      const mills = quoteMills(body?.kind, body || {})
      const v = load()
      return { action: body?.kind, estimateUsd: millsToUsd(mills), ...spendView(v), wouldRefuse: v.spentMills + mills > v.capMills }
    },
    async post(body) { return this._write('post', body) },
    async reply(body) { return this._write('reply', body) },
    async thread(body) {
      const posts = Array.isArray(body?.posts) ? body.posts : []
      if (!posts.length || posts.length > 25) throw fail(400, 'A thread needs 1 to 25 posts.')
      posts.forEach(textOk)
      const started = await begin('thread', { ...body, posts })
      const ids = []
      let replyTo = ''
      for (const text of posts) {
        const json = { text: textOk(text) }
        if (replyTo) json.reply = { in_reply_to_tweet_id: replyTo }
        const res = await apiFetch(net, started.acct.accessToken, 'POST', '/2/tweets', { json })
        replyTo = res.data?.id || replyTo
        if (res.data?.id) ids.push(res.data.id)
      }
      return money(load(), started.mills, { ids })
    },
    async dm(body) {
      textOk(body?.text)
      const started = await begin('dm', body)
      const id = await lookup(started.acct.accessToken, body.to)
      const res = await apiFetch(net, started.acct.accessToken, 'POST', `/2/dm_conversations/with/${id}/messages`, { json: { text: textOk(body.text) } })
      return money(load(), started.mills, { id: res.data?.dm_event_id || res.data?.id || '', to: id })
    },
    async mentions(accountId, max) {
      const n = clampMax(max)
      const started = await begin('mentions', { accountId, max: n })
      const res = await apiFetch(net, started.acct.accessToken, 'GET', `${U}/${started.acct.id}/mentions`, { query: { max_results: n, 'tweet.fields': 'created_at,author_id' } })
      return money(load(), started.mills, { data: res.data || [] })
    },
    async followers(accountId, userId, username, max) {
      const n = clampMax(max)
      const started = await begin('followers', { accountId, userId, username, max: n })
      const id = userId || (username ? await lookup(started.acct.accessToken, username) : started.acct.id)
      const res = await apiFetch(net, started.acct.accessToken, 'GET', `${U}/${id}/followers`, { query: { max_results: n, 'user.fields': 'created_at,description,public_metrics,verified' } })
      return money(load(), started.mills, { data: res.data || [] })
    },
    async block(body) { return this._moderate('block', body, 'blocking') },
    async mute(body) { return this._moderate('mute', body, 'muting') },
    async _write(kind, body) {
      const text = textOk(body?.text)
      if (kind === 'reply' && !/^\d+$/.test(String(body?.inReplyTo || ''))) throw fail(400, 'Reply needs the post id.')
      const started = await begin(kind, { ...body, text })
      const json = { text }
      if (kind === 'reply') json.reply = { in_reply_to_tweet_id: String(body.inReplyTo) }
      const res = await apiFetch(net, started.acct.accessToken, 'POST', '/2/tweets', { json })
      return money(load(), started.mills, { id: res.data?.id || '' })
    },
    async _moderate(kind, body, path) {
      if (!body?.targetId) throw fail(400, 'Name the account to update.')
      const started = await begin(kind, body)
      const id = await lookup(started.acct.accessToken, body.targetId)
      const res = await apiFetch(net, started.acct.accessToken, 'POST', `${U}/${started.acct.id}/${path}`, { json: { target_user_id: id } })
      return money(load(), started.mills, { data: res.data || { target: id } })
    },
    browser: () => browserView(loadBrowser()),
    browserSettings(body) {
      const s = loadBrowser()
      s.settings = cleanSettings(body, s.settings)
      saveBrowser(s)
      return browserView(s)
    },
    browserObserve(body) {
      const s = loadBrowser()
      const nowDate = new Date(now())
      const out = observe(s, s.settings, body || {}, nowDate, rng)
      saveBrowser(out.state)
      appendLog(out.log)
      return { ...browserView(out.state), actions: out.actions }
    },
    browserPublish(body) {
      const s = loadBrowser()
      const out = releaseDraft(s, s.settings, body?.draftId, body?.confirm === true)
      if (!out.ok) throw fail(out.status, out.error)
      saveBrowser(s)
      appendLog([{ kind: out.clickPost ? 'publish' : 'draft', username: out.username, detail: out.clickPost ? 'auto-post is on' : 'released to the composer' }])
      return { text: out.text, username: out.username, clickPost: out.clickPost, composer: out.composer }
    },
    browserResume() {
      const s = loadBrowser()
      s.phase = 'idle'
      s.needsHuman = null
      s.unreadStreak = 0
      saveBrowser(s)
      appendLog([{ kind: 'resume', detail: 'you took the window back' }])
      return browserView(s)
    },
  }
}

function textOk(text) {
  const s = String(text ?? '')
  if (!s.trim() || s.length > 25000) throw fail(400, 'Text is empty or too long.')
  return s
}
function clampMax(n) {
  const x = Math.floor(Number(n) || 10)
  return Math.min(100, Math.max(5, x))
}

export function callbackHtml(ok) {
  const msg = ok
    ? 'This X account is connected. You can close this tab and return to AIME.'
    : 'AIME could not connect this account. Return to AIME and try again.'
  return `<!doctype html><meta charset="utf-8"><title>AIME</title><p>${msg}</p>`
}

export async function handleX(svc, req, res, url, readBody, send, port) {
  const p = url.pathname
  const method = req.method
  try {
    if (method === 'GET' && p === '/api/x/oauth/callback') {
      let ok = false
      try { ok = await svc.oauthCallback(url.searchParams.get('code'), url.searchParams.get('state'), port) } catch { ok = false }
      res.writeHead(ok ? 200 : 400, { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store', 'x-content-type-options': 'nosniff', 'content-security-policy': "default-src 'none'" })
      res.end(callbackHtml(ok))
      return
    }
    if (method === 'GET' && p === '/api/x/prices') return send(res, 200, svc.prices())
    if (method === 'GET' && p === '/api/x/spend') return send(res, 200, svc.spend())
    if (method === 'POST' && p === '/api/x/spend') return send(res, 200, svc.setCap((await readBody()).capUsd))
    if (method === 'GET' && p === '/api/x/app') return send(res, 200, svc.app())
    if (method === 'POST' && p === '/api/x/app') return send(res, 200, svc.setApp(await readBody()))
    if (method === 'GET' && p === '/api/x/accounts') return send(res, 200, { accounts: svc.accounts() })
    if (method === 'POST' && p === '/api/x/accounts/remove') return send(res, 200, svc.removeAccount((await readBody()).accountId))
    if (method === 'POST' && p === '/api/x/oauth/start') return send(res, 200, svc.oauthStart(await readBody(), port))
    if (method === 'POST' && p === '/api/x/estimate') return send(res, 200, svc.estimate(await readBody()))
    if (method === 'POST' && p === '/api/x/post') return send(res, 200, await svc.post(await readBody()))
    if (method === 'POST' && p === '/api/x/reply') return send(res, 200, await svc.reply(await readBody()))
    if (method === 'POST' && p === '/api/x/thread') return send(res, 200, await svc.thread(await readBody()))
    if (method === 'POST' && p === '/api/x/dm') return send(res, 200, await svc.dm(await readBody()))
    if (method === 'GET' && p === '/api/x/mentions') return send(res, 200, await svc.mentions(url.searchParams.get('accountId'), url.searchParams.get('max')))
    if (method === 'GET' && p === '/api/x/followers') return send(res, 200, await svc.followers(url.searchParams.get('accountId'), url.searchParams.get('userId'), url.searchParams.get('username'), url.searchParams.get('max')))
    if (method === 'POST' && p === '/api/x/block') return send(res, 200, await svc.block(await readBody()))
    if (method === 'POST' && p === '/api/x/mute') return send(res, 200, await svc.mute(await readBody()))
    if (method === 'GET' && p === '/api/x/browser') return send(res, 200, svc.browser())
    if (method === 'POST' && p === '/api/x/browser/settings') return send(res, 200, svc.browserSettings(await readBody()))
    if (method === 'POST' && p === '/api/x/browser/observe') return send(res, 200, svc.browserObserve(await readBody()))
    if (method === 'POST' && p === '/api/x/browser/publish') return send(res, 200, svc.browserPublish(await readBody()))
    if (method === 'POST' && p === '/api/x/browser/resume') return send(res, 200, svc.browserResume())
    send(res, 404, { error: 'not found' })
  } catch (e) {
    if (!res.headersSent) send(res, e.status || 500, { error: svc.redact(e.message) })
  }
}
