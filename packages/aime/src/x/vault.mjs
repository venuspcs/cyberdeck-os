// Encrypted local store for the X app credentials and per-account tokens.
// The key and the ciphertext live in the AIME config directory, never in the source tree.
import fs from 'node:fs'
import path from 'node:path'
import crypto from 'node:crypto'

const KEY = 'x-vault.key'
const DATA = 'x-vault.json'

function keyPath(dir) { return path.join(dir, KEY) }
function dataPath(dir) { return path.join(dir, DATA) }

function writeSecret(file, buf) {
  fs.mkdirSync(path.dirname(file), { recursive: true })
  fs.writeFileSync(file, buf, { mode: 0o600 })
  try { fs.chmodSync(file, 0o600) } catch { /* a filesystem that ignores mode still holds the file */ }
}

function loadKey(dir) {
  const f = keyPath(dir)
  try {
    const b = fs.readFileSync(f)
    if (b.length === 32) return b
  } catch (e) {
    if (e.code !== 'ENOENT') throw new Error('X token store cannot be read. Refusing to replace it.')
  }
  const k = crypto.randomBytes(32)
  writeSecret(f, k)
  return k
}

export function seal(dir, obj) {
  const key = loadKey(dir)
  const iv = crypto.randomBytes(12)
  const cipher = crypto.createCipheriv('aes-256-gcm', key, iv)
  const data = Buffer.concat([cipher.update(JSON.stringify(obj), 'utf8'), cipher.final()])
  const wrapped = { v: 1, iv: iv.toString('base64'), tag: cipher.getAuthTag().toString('base64'), data: data.toString('base64') }
  writeSecret(dataPath(dir), JSON.stringify(wrapped))
}

export function openVault(dir) {
  const f = dataPath(dir)
  if (!fs.existsSync(f)) return { app: {}, accounts: [] }
  let wrapped
  try { wrapped = JSON.parse(fs.readFileSync(f, 'utf8')) } catch {
    throw new Error('X token store is corrupt. Refusing to replace it.')
  }
  try {
    const key = loadKey(dir)
    const decipher = crypto.createDecipheriv('aes-256-gcm', key, Buffer.from(wrapped.iv, 'base64'))
    decipher.setAuthTag(Buffer.from(wrapped.tag, 'base64'))
    const raw = Buffer.concat([decipher.update(Buffer.from(wrapped.data, 'base64')), decipher.final()]).toString('utf8')
    const obj = JSON.parse(raw)
    if (!obj || typeof obj !== 'object' || Array.isArray(obj)) throw new Error('shape')
    obj.app = obj.app && typeof obj.app === 'object' ? obj.app : {}
    obj.accounts = Array.isArray(obj.accounts) ? obj.accounts : []
    obj.spentMills = Number.isInteger(obj.spentMills) && obj.spentMills >= 0 ? obj.spentMills : 0
    obj.capMills = Number.isInteger(obj.capMills) && obj.capMills >= 0 ? obj.capMills : 0
    obj.ledger = Array.isArray(obj.ledger) ? obj.ledger.slice(-200) : []
    return obj
  } catch (e) {
    if (e.message === 'X token store cannot be read. Refusing to replace it.') throw e
    throw new Error('X token store is corrupt. Refusing to replace it.')
  }
}

export function emptyVault() {
  return { app: {}, accounts: [], spentMills: 0, capMills: 0, ledger: [] }
}
