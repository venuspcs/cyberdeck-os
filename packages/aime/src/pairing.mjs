// The pairing secret is generated here. A short human code is rejected.
import crypto from 'node:crypto'

export const MIN_PAIRING_CHARS = 64

export function newPairingSecret() {
  return crypto.randomBytes(32).toString('hex')
}

export function pairingAcceptable(code) {
  return typeof code === 'string' && /^[0-9a-f]{64}$/.test(code)
}

// A 1.0.2-era 32-character code is not a pairing secret. The port stays closed until a new one is generated.
export function pairingProblem(code) {
  const s = String(code || '').trim()
  if (!s || pairingAcceptable(s)) return ''
  if (/^[0-9a-f]{32}$/i.test(s) || (s.length > 0 && s.length < MIN_PAIRING_CHARS)) return 'short'
  return 'invalid'
}

// Not a prefix of SHA-256(code). Offline cracking of a broadcast needs the secret itself.
export function pairingTag(code, nonce) {
  return crypto.createHmac('sha256', Buffer.from(String(code))).update(String(nonce)).digest('hex').slice(0, 16)
}
