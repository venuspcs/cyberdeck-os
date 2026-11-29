// Official X API (OAuth 2.0 user context, one token per account). Tokens are never sent to any other host.
import crypto from 'node:crypto'
import { postAction, priceOf } from './costs.mjs'

export const API_ORIGIN = 'https://api.x.com'
export const AUTHORIZE_URL = 'https://twitter.com/i/oauth2/authorize'
export const SCOPES = ['tweet.read', 'tweet.write', 'users.read', 'follows.read', 'offline.access', 'dm.read', 'dm.write', 'block.read', 'block.write', 'mute.read', 'mute.write']

const HOSTS = new Set(['api.x.com', 'api.twitter.com'])

export function b64url(buf) {
  return Buffer.from(buf).toString('base64').replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')
}

export function pkce() {
  const verifier = b64url(crypto.randomBytes(32))
  const challenge = b64url(crypto.createHash('sha256').update(verifier).digest())
  return { verifier, challenge }
}

export function authorizeUrl({ clientId, redirectUri, state, challenge }) {
  const u = new URL(AUTHORIZE_URL)
  u.searchParams.set('response_type', 'code')
  u.searchParams.set('client_id', clientId)
  u.searchParams.set('redirect_uri', redirectUri)
  u.searchParams.set('scope', SCOPES.join(' '))
  u.searchParams.set('state', state)
  u.searchParams.set('code_challenge', challenge)
  u.searchParams.set('code_challenge_method', 'S256')
  return u.toString()
}

export function assertApiUrl(url) {
  const u = new URL(url)
  if (u.protocol !== 'https:' || !HOSTS.has(u.hostname)) throw new Error('refusing to send an X token to this host')
  return u
}

function basic(clientId, clientSecret) {
  return 'Basic ' + Buffer.from(`${clientId}:${clientSecret}`).toString('base64')
}

export async function tokenRequest(fetchImpl, { clientId, clientSecret, form }) {
  const url = API_ORIGIN + '/2/oauth2/token'
  assertApiUrl(url)
  const headers = { 'content-type': 'application/x-www-form-urlencoded' }
  const body = new URLSearchParams(form)
  if (clientSecret) headers.authorization = basic(clientId, clientSecret)
  else body.set('client_id', clientId)
  const res = await fetchImpl(url, { method: 'POST', headers, body })
  const json = await readJson(res)
  if (!res.ok) {
    const e = new Error('X rejected the token exchange')
    e.status = res.status === 401 ? 401 : 502
    throw e
  }
  return json
}

async function readJson(res) {
  const text = typeof res.text === 'function' ? await res.text() : ''
  if (!text) return {}
  try { return JSON.parse(text) } catch { return {} }
}

export async function apiFetch(fetchImpl, token, method, pathname, { query, json } = {}) {
  const u = new URL(API_ORIGIN + pathname)
  for (const [k, v] of Object.entries(query || {})) if (v != null && v !== '') u.searchParams.set(k, String(v))
  assertApiUrl(u)
  const headers = { authorization: `Bearer ${token}` }
  const init = { method, headers }
  if (json !== undefined) { headers['content-type'] = 'application/json'; init.body = JSON.stringify(json) }
  const res = await fetchImpl(u, init)
  const body = await readJson(res)
  if (!res.ok) {
    const e = new Error('X API request failed')
    e.status = res.status >= 400 && res.status < 500 ? res.status : 502
    throw e
  }
  return body
}

export function publicAccount(a) {
  return { id: a.id, username: a.username || '', name: a.name || '', label: a.label || '', expiresAt: a.expiresAt || 0 }
}

export function quoteMills(kind, body) {
  if (kind === 'post' || kind === 'reply') return priceOf(postAction(body.text), 1)
  if (kind === 'thread') return (body.posts || []).reduce((n, text) => n + priceOf(postAction(text), 1), 0)
  if (kind === 'dm') return priceOf('user_read', body.to && !/^\d+$/.test(String(body.to)) ? 1 : 0) + priceOf('dm', 1)
  if (kind === 'block' || kind === 'mute') {
    const lookup = body.targetId && !/^\d+$/.test(String(body.targetId)) ? priceOf('user_read', 1) : 0
    return lookup + priceOf(kind, 1)
  }
  if (kind === 'mentions') return priceOf('post_read', body.max || 10)
  if (kind === 'followers') return priceOf('follower_read', body.max || 10) + (body.username && !body.userId ? priceOf('user_read', 1) : 0)
  if (kind === 'connect') return priceOf('user_read', 1)
  throw new Error('unknown X action')
}
