// Encrypted local store for the X app credentials and per-account tokens.
// Ciphertext stays in the config directory. The key is in the Secret Service, or in the runtime directory the agent sandbox cannot see.
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import crypto from 'node:crypto'
import { spawnSync } from 'node:child_process'

const KEY = 'x-vault.key'
const DATA = 'x-vault.json'

function dataPath(dir) { return path.join(dir, DATA) }
function legacyKeyPath(dir) { return path.join(dir, KEY) }

export function vaultKeyPath() {
  const base = process.env.XDG_RUNTIME_DIR || path.join(os.tmpdir(), `aime-runtime-${process.getuid?.() ?? process.uid}`)
  const dir = path.join(base, 'aime')
  fs.mkdirSync(dir, { recursive: true, mode: 0o700 })
  try { fs.chmodSync(dir, 0o700) } catch { /* already private */ }
  return path.join(dir, KEY)
}

function secretTool() {
  for (const p of ['/usr/bin/secret-tool', '/app/bin/secret-tool']) {
    try { if (fs.statSync(p).isFile()) return p } catch { /* next */ }
  }
  return ''
}

function lookupSecret() {
  const tool = secretTool()
  if (!tool) return null
  const got = spawnSync(tool, ['lookup', 'application', 'aime', 'item', 'x-vault'], { encoding: 'utf8' })
  if (got.status !== 0 || !got.stdout.trim()) return null
  const buf = Buffer.from(got.stdout.trim(), 'base64')
  return buf.length === 32 ? buf : null
}

function storeSecret(key) {
  const tool = secretTool()
  if (!tool) return false
  const got = spawnSync(tool, ['store', '--label=AIME X vault', 'application', 'aime', 'item', 'x-vault'], { input: key.toString('base64') })
  return got.status === 0
}

function writeSecret(file, buf) {
  fs.mkdirSync(path.dirname(file), { recursive: true })
  fs.writeFileSync(file, buf, { mode: 0o600 })
  try { fs.chmodSync(file, 0o600) } catch { /* a filesystem that ignores mode still holds the file */ }
}

function loadKey(dir) {
  const fromService = lookupSecret()
  if (fromService) return fromService
  const file = vaultKeyPath()
  try {
    const b = fs.readFileSync(file)
    if (b.length === 32) return b
  } catch (e) {
    if (e.code !== 'ENOENT') throw new Error('X token store cannot be read. Refusing to replace it.')
  }
  try {
    const old = fs.readFileSync(legacyKeyPath(dir))
    if (old.length === 32) {
      if (!storeSecret(old)) writeSecret(file, old)
      try { fs.rmSync(legacyKeyPath(dir)) } catch { /* leave it only if delete fails */ }
      return old
    }
  } catch { /* no legacy key */ }
  const k = crypto.randomBytes(32)
  if (!storeSecret(k)) writeSecret(file, k)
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
