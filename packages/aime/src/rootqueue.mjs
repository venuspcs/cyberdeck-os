// Agent root requests wait in a queue. They expire. They never start a password prompt.
import fs from 'node:fs'
import path from 'node:path'
import { formatLocal } from './localtime.mjs'

export const ROOT_TTL_MS = 10 * 60 * 1000

export function splitRootRequests(list, now) {
  const pending = []
  const expired = []
  for (const req of list) {
    if (req.status !== 'pending') continue
    if (now - Number(req.requested || now) >= ROOT_TTL_MS) expired.push(req)
    else pending.push(req)
  }
  return { pending, expired }
}

export function auditLine({ source, feature, action, why, outcome, when = Date.now() }) {
  const stamp = formatLocal(when)
  const fields = { source, feature, action, why, outcome }
  const body = Object.entries(fields).map(([key, value]) => `${key}=${JSON.stringify(String(value ?? ''))}`).join(' ')
  return `${stamp} ${body}`
}

export function appendAudit(dir, fields) {
  fs.mkdirSync(dir, { recursive: true, mode: 0o700 })
  try { fs.chmodSync(dir, 0o700) } catch { /* already private */ }
  const file = path.join(dir, 'audit.log')
  fs.appendFileSync(file, auditLine(fields) + '\n', { mode: 0o600 })
  try { fs.chmodSync(file, 0o600) } catch { /* mode flag */ }
}
