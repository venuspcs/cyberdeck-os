// Per-process session token. Loopback is not enough: every local process could
// otherwise drive the API. The GUI reads the same file. Agents do not get it.
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import crypto from 'node:crypto'

export function runtimeDir() {
  const base = process.env.XDG_RUNTIME_DIR || path.join(os.tmpdir(), `aime-runtime-${process.getuid?.() ?? process.uid}`)
  const dir = path.join(base, 'aime')
  fs.mkdirSync(dir, { recursive: true, mode: 0o700 })
  // The /tmp fallback is a predictable name any user can create first. Refuse a folder this user does not own.
  if (!process.env.XDG_RUNTIME_DIR) assertOwnDir(base)
  const st = fs.lstatSync(dir)
  if (st.isDirectory() && !st.isSymbolicLink() && st.uid === process.getuid?.()) {
    try { fs.chmodSync(dir, 0o700) } catch { /* checked below */ }
  }
  assertOwnDir(dir)
  return dir
}

// True directory (not a link), owned by this user. Windows has no uid, so the check is skipped there.
export function assertOwnDir(dir, uid = process.getuid?.()) {
  const st = fs.lstatSync(dir)
  if (!st.isDirectory()) throw new Error(`AIME runtime folder is not a directory: ${dir}`)
  if (uid != null && st.uid !== uid) throw new Error(`AIME runtime folder belongs to another user: ${dir}`)
  if (uid != null && (st.mode & 0o077) !== 0) throw new Error(`AIME runtime folder is open to other users (mode ${(st.mode & 0o777).toString(8)}): ${dir}`)
}

export function tokenPath() {
  return path.join(runtimeDir(), 'api-token')
}

export function socketPath() {
  return path.join(runtimeDir(), 'api.sock')
}

export function pairingSecretPath() {
  return path.join(runtimeDir(), 'pairing-secret')
}

export const TOKEN_MAX_AGE_MS = 12 * 60 * 60 * 1000

export function loadSessionToken() {
  const file = tokenPath()
  try {
    const cur = fs.readFileSync(file, 'utf8').trim()
    const age = Date.now() - fs.statSync(file).mtimeMs
    if (/^[0-9a-f]{64}$/.test(cur) && age >= 0 && age < TOKEN_MAX_AGE_MS) return cur
  } catch { /* mint a new one */ }
  const token = crypto.randomBytes(32).toString('hex')
  fs.writeFileSync(file, token + '\n', { mode: 0o600 })
  try { fs.chmodSync(file, 0o600) } catch { /* mode flag is the request */ }
  return token
}

export function bearerMatches(header, token) {
  const got = Buffer.from(String(header || ''))
  const want = Buffer.from(`Bearer ${token}`)
  if (got.length !== want.length || !token) return false
  return crypto.timingSafeEqual(got, want)
}

export function tokenEquals(got, token) {
  const a = Buffer.from(String(got || ''))
  const b = Buffer.from(String(token || ''))
  if (!token || a.length !== b.length) return false
  return crypto.timingSafeEqual(a, b)
}

export function cookieValue(header, name) {
  for (const part of String(header || '').split(';')) {
    const i = part.indexOf('=')
    if (i < 0) continue
    if (part.slice(0, i).trim() === name) return part.slice(i + 1).trim()
  }
  return ''
}

export function newJobToken() {
  return crypto.randomBytes(32).toString('hex')
}
