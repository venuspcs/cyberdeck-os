// The pairing secret is generated here. A short human code is rejected.
import crypto from 'node:crypto'

export const MIN_PAIRING_CHARS = 32

export function newPairingSecret() {
  return crypto.randomBytes(16).toString('hex')
}

export function pairingAcceptable(code) {
  return typeof code === 'string' && code.length >= MIN_PAIRING_CHARS && !/\s/.test(code)
}

// Not a prefix of SHA-256(code). Offline cracking of a broadcast needs the secret itself.
export function pairingTag(code, nonce) {
  return crypto.createHmac('sha256', Buffer.from(String(code))).update(String(nonce)).digest('hex').slice(0, 16)
}
