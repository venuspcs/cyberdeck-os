// Browser-mode rules: score a profile, keep a human pace, and stop for the person.
// Nothing here talks to the network or to the X API.

export const BLOCK_AT = 0.75
export const DEFAULT_BROWSER = {
  autoPost: false,
  profileViewsPerDay: 40,
  blocksPerDay: 15,
  delayMinSec: 8,
  delayMaxSec: 25,
  quietStart: '23:00',
  quietEnd: '07:00',
  blockAt: BLOCK_AT,
  maxDepth: 2,
  scrollsPerList: 3,
}

const SCAM = ['giveaway', 'airdrop', 'seed phrase', 'double your', 'whatsapp', 'telegram', 'cash app', 'cashapp', 'gift card', 'wire transfer', 'send btc', 'dm for']
const CHARITY = ['disabled veteran', 'stolen valor', 'va claim', 'veteran charity', 'support our troops', 'wounded warrior']
const HANDOFF_URL = /\/i\/flow\/login|\/login|\/i\/flow\/two-factor|\/account\/access|login_challenge|\/i\/flow\/signup/i
const HANDOFF_TEXT = /verify you are human|are you a robot|unusual login|account (is )?locked|confirm your identity|verification code|we sent you a code|enter your code|arkose|captcha|suspicious login/i

export function freshBrowser() {
  return {
    phase: 'idle', queue: [], seen: [], viewsToday: 0, blocksToday: 0, day: '',
    unreadStreak: 0, drafts: [], draftSeq: 0, needsHuman: null, scrolls: {}, settings: { ...DEFAULT_BROWSER },
  }
}

function clampInt(n, lo, hi, fallback) {
  const x = Math.floor(Number(n))
  if (!Number.isInteger(x)) return fallback
  return Math.min(hi, Math.max(lo, x))
}
function clock(s) { return /^([01]\d|2[0-3]):[0-5]\d$/.test(String(s || '')) }

export function cleanSettings(input, prev = DEFAULT_BROWSER) {
  const s = { ...DEFAULT_BROWSER, ...prev }
  const src = input && typeof input === 'object' ? input : {}
  if ('autoPost' in src) s.autoPost = src.autoPost === true
  if ('profileViewsPerDay' in src) s.profileViewsPerDay = clampInt(src.profileViewsPerDay, 1, 200, s.profileViewsPerDay)
  if ('blocksPerDay' in src) s.blocksPerDay = clampInt(src.blocksPerDay, 1, 100, s.blocksPerDay)
  if ('delayMinSec' in src) s.delayMinSec = clampInt(src.delayMinSec, 3, 120, s.delayMinSec)
  if ('delayMaxSec' in src) s.delayMaxSec = clampInt(src.delayMaxSec, s.delayMinSec, 180, Math.max(s.delayMinSec, s.delayMaxSec))
  if (s.delayMaxSec < s.delayMinSec) s.delayMaxSec = s.delayMinSec
  if (clock(src.quietStart)) s.quietStart = src.quietStart
  if (clock(src.quietEnd)) s.quietEnd = src.quietEnd
  if ('blockAt' in src) {
    const n = Number(src.blockAt)
    if (Number.isFinite(n) && n >= BLOCK_AT && n <= 1) s.blockAt = Math.round(n * 100) / 100
  }
  s.maxDepth = 2
  s.scrollsPerList = 3
  return s
}

export function minutes(hhmm) {
  const m = String(hhmm || '').match(/^(\d{2}):(\d{2})$/)
  if (!m) return null
  return Number(m[1]) * 60 + Number(m[2])
}

export function inQuietHours(now, settings) {
  const a = minutes(settings.quietStart), b = minutes(settings.quietEnd)
  if (a == null || b == null || a === b) return false
  const t = now.getHours() * 60 + now.getMinutes()
  return a < b ? (t >= a && t < b) : (t >= a || t < b)
}

export function delayMs(settings, rng = Math.random) {
  const a = settings.delayMinSec * 1000
  const b = Math.max(a, settings.delayMaxSec * 1000)
  return Math.round(a + (b - a) * rng())
}

export function dayKey(now) {
  const y = now.getFullYear(), m = String(now.getMonth() + 1).padStart(2, '0'), d = String(now.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

export function ageInDays(value, now) {
  if (value == null || value === '') return null
  if (typeof value === 'number' && Number.isFinite(value)) return (now - new Date(value)) / 86400000
  const s = String(value)
  if (/^\d{4}-\d{2}-\d{2}/.test(s)) {
    const t = Date.parse(s)
    if (!Number.isNaN(t)) return (now - t) / 86400000
  }
  const m = s.match(/Joined\s+([A-Za-z]+)\s+(\d{4})/i)
  if (!m) return null
  const t = Date.parse(`${m[1]} 1, ${m[2]} UTC`)
  if (Number.isNaN(t)) return null
  return (now - t) / 86400000
}

function asCount(n) {
  if (n == null || n === '') return null
  if (typeof n === 'number' && Number.isFinite(n)) return n
  const s = String(n).trim().toLowerCase().replace(/,/g, '')
  const m = s.match(/^(\d+(?:\.\d+)?)(k|m)?$/)
  if (!m) return null
  const x = Number(m[1])
  if (m[2] === 'k') return x * 1000
  if (m[2] === 'm') return x * 1000000
  return x
}

export function cleanUser(name) {
  const s = String(name || '').replace(/^@/, '')
  return /^[A-Za-z0-9_]{1,15}$/.test(s) ? s : ''
}

export function scoreProfile(p, now = new Date()) {
  if (!p || !cleanUser(p.username) || p.incomplete) return { score: 0, reasons: ['profile unreadable'], unreadable: true }
  let score = 0
  const reasons = []
  const blob = `${p.displayName || ''}\n${p.bio || ''}`.toLowerCase()
  const age = ageInDays(p.createdAt || p.joined, now)
  if (age != null && age >= 0 && age < 14) { score += 0.25; reasons.push('account under 14 days') }
  else if (age != null && age >= 0 && age < 90) { score += 0.1; reasons.push('account under 90 days') }
  const followers = asCount(p.followers), following = asCount(p.following)
  if (following != null && followers != null && following >= 200 && following > 20 * Math.max(followers, 1)) {
    score += 0.2; reasons.push('following far above followers')
  }
  if (p.defaultAvatar === true) { score += 0.1; reasons.push('default picture') }
  if (!p.verified && /\b(official|support|helpdesk|admin)\b/i.test(p.displayName || '')) {
    score += 0.2; reasons.push('official-style name without a verification mark')
  }
  const scamHits = SCAM.filter(k => blob.includes(k))
  if (scamHits.length >= 2) { score += 0.45; reasons.push('several scam phrases') }
  else if (scamHits.length === 1) { score += 0.35; reasons.push('scam phrase') }
  const charity = CHARITY.some(k => blob.includes(k))
  if (charity && (p.hasUrl === true || /https?:\/\//.test(blob))) {
    score += 0.25; reasons.push('charity or veteran appeal with a link')
  }
  if (/bit\.ly|tinyurl|t\.co\/|linktr\.ee/.test(blob)) { score += 0.15; reasons.push('shortened or link-hub url') }
  score = Math.min(1, Math.round(score * 100) / 100)
  return { score, reasons, unreadable: false }
}

export function pageKind(url) {
  let u
  try { u = new URL(String(url || '')) } catch { return 'other' }
  if (u.protocol !== 'https:' && u.protocol !== 'http:') return 'other'
  const host = u.hostname.toLowerCase().replace(/^www\./, '')
  if (host !== 'x.com' && host !== 'twitter.com' && host !== 'mobile.x.com') return 'other'
  if (HANDOFF_URL.test(u.pathname)) return 'handoff'
  if (/\/followers\/?$/.test(u.pathname)) return 'followers'
  const one = u.pathname.match(/^\/([A-Za-z0-9_]{1,15})\/?$/)
  const reserved = new Set(['home', 'explore', 'notifications', 'messages', 'settings', 'compose', 'search', 'i', 'intent', 'share', 'login', 'signup', 'tos', 'privacy'])
  if (one && !reserved.has(one[1].toLowerCase())) return 'profile'
  return 'other'
}

// The handle in a profile address. The page text is written by the account owner, so it is never the source.
export function profileUser(url) {
  if (pageKind(url) !== 'profile') return ''
  return cleanUser(new URL(String(url)).pathname.replace(/^\/|\/$/g, ''))
}

export function handoffReason(url, title, text) {
  if (pageKind(url) === 'handoff') return 'X is showing a sign-in or check. The scan is stopped.'
  const blob = `${title || ''}\n${text || ''}`
  if (HANDOFF_TEXT.test(blob)) return 'X is asking for a person (login, code, captcha, or a warning). The scan is stopped.'
  return ''
}

function xUrl(username, kind) {
  return kind === 'followers' ? `https://x.com/${username}/followers` : `https://x.com/${username}`
}

function draftFor(state, username, scored, now) {
  state.draftSeq = (state.draftSeq || 0) + 1
  return {
    id: 'd' + state.draftSeq,
    username,
    score: scored.score,
    status: 'draft',
    at: now.toISOString(),
    text: `Warning: @${username} matches scam patterns (${scored.reasons.join(', ') || 'score ' + scored.score}). Do not send money or codes.`,
  }
}

function stop(state, log, reason, phase) {
  state.phase = phase || 'idle'
  if (phase === 'needs_human') state.needsHuman = reason
  log.push({ kind: phase === 'needs_human' ? 'handoff' : 'stop', detail: reason })
  const type = phase === 'needs_human' ? 'handoff' : 'stop'
  return { state, actions: [{ type, reason }], log }
}

function waitThen(settings, rng, actions) {
  actions.push({ type: 'wait', ms: delayMs(settings, rng) })
  return actions
}

export function observe(state, settings, obs, now = new Date(), rng = Math.random) {
  const s = state
  const cfg = cleanSettings(settings, settings)
  s.settings = cfg
  const log = []
  const today = dayKey(now)
  if (s.day !== today) { s.day = today; s.viewsToday = 0; s.blocksToday = 0 }
  if (obs && obs.resume === true) { s.phase = 'running'; s.needsHuman = null; s.unreadStreak = 0 }
  if (obs && obs.blockFailed === true) {
    s.needsHuman = 'The block control was not on the page. The scan is stopped.'
    return stop(s, log, s.needsHuman, 'needs_human')
  }
  if (s.phase === 'needs_human' && !(obs && obs.resume === true)) {
    return { state: s, actions: [{ type: 'handoff', reason: s.needsHuman || 'waiting for you' }], log }
  }
  if (obs && obs.advance === true) {
    const next = s.queue.shift()
    if (!next) return stop(s, log, 'nothing left in the queue')
    log.push({ kind: 'open', username: next.username, detail: next.kind })
    return { state: s, actions: waitThen(cfg, rng, [{ type: 'open', url: xUrl(next.username, next.kind), depth: next.depth, kind: next.kind }]), log }
  }
  const url = obs?.url || ''
  const why = handoffReason(url, obs?.title, obs?.text)
  if (why) { s.needsHuman = why; return stop(s, log, why, 'needs_human') }
  if (inQuietHours(now, cfg)) return stop(s, log, 'quiet hours', 'quiet')
  const kind = pageKind(url)
  if (kind === 'followers') {
    const depth = clampInt(obs.depth, 1, 2, 1)
    const names = []
    for (const cell of (obs.cells || []).slice(0, 20)) {
      const username = cleanUser(cell?.username)
      if (!username || s.seen.includes(username) || s.queue.some(q => q.username === username)) continue
      if (s.queue.length >= 100) break
      s.queue.push({ username, depth, kind: 'profile' })
      names.push(username)
    }
    log.push({ kind: 'list', detail: `${names.length} accounts queued` })
    const key = url.split('?')[0]
    s.scrolls = s.scrolls || {}
    const scrolls = s.scrolls[key] || 0
    if (names.length && scrolls < cfg.scrollsPerList) {
      s.scrolls[key] = scrolls + 1
      return { state: s, actions: waitThen(cfg, rng, [{ type: 'scroll' }]), log }
    }
    const next = s.queue.shift()
    if (!next) return stop(s, log, 'no accounts on this page')
    return { state: s, actions: waitThen(cfg, rng, [{ type: 'open', url: xUrl(next.username, next.kind), depth: next.depth, kind: next.kind }]), log }
  }
  if (kind === 'profile') {
    const profile = obs.profile || {}
    const username = profileUser(url)
    const claimed = cleanUser(profile.username)
    const depth = clampInt(obs.depth, 1, 2, 1)
    if (!username) return stop(s, log, 'Could not read this profile. The scan is stopped so it does not guess.', 'needs_human')
    if (claimed && claimed.toLowerCase() !== username.toLowerCase()) {
      s.needsHuman = `This page is @${username} and its text names @${claimed}. The scan is stopped so it does not act on the wrong account.`
      return stop(s, log, s.needsHuman, 'needs_human')
    }
    if (!s.seen.includes(username)) {
      if (s.viewsToday >= cfg.profileViewsPerDay) return stop(s, log, 'daily profile view cap', 'capped')
      s.viewsToday++
      s.seen.push(username)
      if (s.seen.length > 500) s.seen.splice(0, s.seen.length - 500)
      const scored = scoreProfile({ ...profile, username }, now)
      log.push({ kind: 'view', username, score: scored.score, detail: scored.reasons.join('; ') })
      const actions = []
      if (scored.unreadable) {
        s.unreadStreak++
        if (s.unreadStreak >= 3) {
          s.needsHuman = 'Could not read profiles. The scan is stopped so it does not guess.'
          return stop(s, log, s.needsHuman, 'needs_human')
        }
      } else {
        s.unreadStreak = 0
        if (scored.score >= cfg.blockAt) {
          const draft = draftFor(s, username, scored, now)
          s.drafts.push(draft)
          if (s.drafts.length > 100) s.drafts.splice(0, s.drafts.length - 100)
          if (s.blocksToday >= cfg.blocksPerDay) log.push({ kind: 'cap', username, detail: 'block cap; draft kept' })
          else {
            s.blocksToday++
            actions.push({ type: 'block', username, score: scored.score })
            log.push({ kind: 'block', username, score: scored.score, detail: 'at or above the block line' })
          }
          if (cfg.autoPost) {
            draft.status = 'published'
            actions.push({ type: 'publish', draftId: draft.id, text: draft.text, username, clickPost: true })
            log.push({ kind: 'publish', username, detail: 'auto-post is on' })
          } else log.push({ kind: 'draft', username, detail: 'waiting for your Publish click' })
        }
      }
      if (depth < cfg.maxDepth && s.queue.length < 100) s.queue.push({ username, depth: depth + 1, kind: 'followers' })
      if (actions.length) return { state: s, actions: waitThen(cfg, rng, actions), log }
    }
    const next = s.queue.shift()
    if (!next) return stop(s, log, 'nothing left in the queue')
    return { state: s, actions: waitThen(cfg, rng, [{ type: 'open', url: xUrl(next.username, next.kind), depth: next.depth, kind: next.kind }]), log }
  }
  log.push({ kind: 'idle', detail: 'Open a profile or a followers page on X.' })
  return { state: s, actions: [{ type: 'stop', reason: 'Open a profile or a followers page on X.' }], log }
}

export function releaseDraft(state, settings, draftId, confirm) {
  const cfg = cleanSettings(settings, settings)
  const d = (state.drafts || []).find(x => x.id === draftId)
  if (!d) return { ok: false, status: 404, error: 'no such draft' }
  if (!cfg.autoPost && confirm !== true) return { ok: false, status: 403, error: 'publish requires your click' }
  if (d.status === 'published') return { ok: false, status: 409, error: 'already published' }
  d.status = cfg.autoPost ? 'published' : 'released'
  return { ok: true, text: d.text, username: d.username, clickPost: cfg.autoPost === true, composer: 'https://x.com/compose/post' }
}
