// Pay-per-use prices for the official X API, in thousandths of a dollar.
// A post that contains a URL is the expensive one. Reads are priced per item requested.

export const PRICE_MILLS = {
  post: 15,
  post_with_url: 200,
  block: 15,
  follow: 15,
  dm: 15,
  mute: 15,
  post_read: 5,
  user_read: 10,
  follower_read: 10,
}

const URL_RE = /https?:\/\/|www\.|\bt\.co\/|x\.com\/|twitter\.com\//i

export function millsToUsd(mills) {
  return Math.round(Number(mills) || 0) / 1000
}

export function usdToMills(usd) {
  const n = Number(usd)
  if (!Number.isFinite(n) || n < 0) return null
  return Math.round(n * 1000)
}

export function postAction(text) {
  return URL_RE.test(String(text || '')) ? 'post_with_url' : 'post'
}

export function priceOf(action, count = 1) {
  const unit = PRICE_MILLS[action]
  if (unit == null) throw new Error('unknown X action')
  const n = Math.max(0, Math.floor(Number(count) || 0))
  return unit * n
}

export function priceTable() {
  const out = {}
  for (const [k, v] of Object.entries(PRICE_MILLS)) out[k] = millsToUsd(v)
  return out
}
