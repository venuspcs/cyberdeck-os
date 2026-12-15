#!/usr/bin/env node
// Repo-wide personal-info check. Owner strings are spelled in pieces so this
// file does not contain them. Upstream license notices and GitHub noreply
// addresses are allowed. Documented firewall CIDRs are allowed.
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = process.argv[2]
  ? path.resolve(process.argv[2])
  : path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const SELF = path.relative(ROOT, fileURLToPath(import.meta.url))
const SKIP_DIR = new Set(['.git', 'node_modules', '__pycache__', 'chroot', 'cache', 'binary'])
const BIN = /\.(png|jpe?g|gif|ico|ttf|otf|woff2?|onnx|gpg|deb|iso|xz|gz)$/i
const OWNER = [
  ['rich', 'ard'],
  ['colb', 'ert'],
  ['tricky', 'dick'],
  ['xne', 'wsnetwork'],
  ['x ne', 'ws network'],
  ['veteran', 'prepper'],
  ['disabled', '_vet'],
  ['cash', '\\.app'],
  ['ven', 'mo\\.com'],
  ['pay', 'pal\\.com'],
  ['patre', 'on\\.com'],
].map((a) => a.join(''))
const ALLOW_LINE = [
  /io\.github\.venuspcs\.AIME/g,
  /github\.com\/venuspcs\/cyberdeck-os/g,
  /venuspcs\/cyberdeck-os/g,
  /users\.noreply\.github\.com/g,
  /192\.168\.0\.0\/16/g,
  /10\.0\.0\.0\/8/g,
  /172\.16\.0\.0\/12/g,
  /127\.0\.0\.1/g,
  // Docker's default bridge gateway (shared Ollama bridge). Not a personal network.
  /172\.17\.0\.1/g,
  // Route-parser doubles in firstboot/docker-egress.test.sh. Not a network.
  /192\.168\.1\.1/g,
  /192\.168\.12\.1/g,
]
const RULES = [
  ['home directory of a real user', /\/home\/(?!user\b|you\b|me\b|name\b)[a-z0-9_.-]+/i],
  ['macOS/Windows user path', /(\/Users\/|C:\\Users\\)[^\/\\\s'"]+/i],
  ['owner name, handle, or payment domain', new RegExp(OWNER.join('|'), 'i')],
  ['Gmail or other email address', /\b[\w.+-]+@(?!example\.)(?!users\.noreply\.github\.com)[\w.-]+\.(com|net|org|io|dev)\b/i],
  ['MAC-based interface name', /\b(?:enx|wlx)[0-9a-f]{12}\b/i],
  ['LAN IP address', /\b(?:192\.168|10\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b/],
]
const LICENSE = /(?:^|\/)(?:OFL-[^/]*|LICENSE|COPYING|NOTICE)(?:\.txt)?$/i
const hits = []

function walk(dir) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    if (entry.name === '.git' || SKIP_DIR.has(entry.name)) continue
    const p = path.join(dir, entry.name)
    if (entry.isDirectory()) walk(p)
    else scan(p)
  }
}

function scan(p) {
  const rel = path.relative(ROOT, p)
  if (rel === SELF || rel.endsWith('packages/aime/test/scrub.test.mjs')) return
  if (BIN.test(p) || LICENSE.test(rel)) return
  let txt
  try {
    txt = fs.readFileSync(p, 'utf8')
  } catch {
    return
  }
  if (txt.includes('\0')) return
  txt.split('\n').forEach((line, i) => {
    let l = line
    for (const allow of ALLOW_LINE) l = l.replace(allow, '')
    for (const [why, re] of RULES) {
      re.lastIndex = 0
      if (re.test(l)) hits.push(`${rel}:${i + 1}: ${why}`)
    }
  })
}

walk(ROOT)
if (hits.length) {
  console.error('PERSONAL INFO CHECK FAILED:\n' + hits.join('\n'))
  process.exit(1)
}
console.log('PASS personal-info check')
