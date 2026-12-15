// Release hygiene: the shipped tree must hold no personal info (usernames, home paths, machine ids, hostnames, LAN IPs, handles, secrets).
// Allowed on purpose: the public project name "Cyberdeck OS", its public app id / repo (io.github.venuspcs.AIME, github.com/venuspcs/cyberdeck-os), and the public X profile @VeteranPrepper.
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url'
const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..'); const SELF = path.relative(ROOT, fileURLToPath(import.meta.url))
const SKIP_DIR = new Set(['node_modules', '.git', '__pycache__', 'fonts']), BIN = /\.(png|jpe?g|gif|ico|ttf|otf|woff2?|onnx|bin|svg)$/i
const ALLOW = [/github\.com\/sponsors\/venuspcs/g, /io\.github\.venuspcs\.AIME/g, /github\.com\/venuspcs\/cyberdeck-os/g, /venuspcs\/cyberdeck-os/g, /Cyberdeck OS/g, /cyberdeck-os/g, /cyberdeck-zram/g, /Cyberdeck Amber/g, /cyberdeck-boot-repair/g, /Ask Cyberdeck/g, /api\/cyberdeck\/ask/g, /\|cyberdeck\//g, /share\/cyberdeck/g, /cyberdeck\/manual/g, /Cyberdeck manual/g, /Cyberdeck OS question/g]  // 2.8.0 Ask Cyberdeck + Repair
// Owner names and handles are spelled in pieces so this guard does not itself contain them.
const OWNER = [['rich', 'ard'], ['colb', 'ert'], ['tricky', 'dick'], ['xne', 'wsnetwork'], ['x ne', 'ws network'], ['veteran', 'prepper'], ['disabled', '_vet'], ['cash', '\\.app'], ['ven', 'mo\\.com']].map(a => a.join(''))
const RULES = [
  ['home directory of a real user', /\/home\/(?!user\b|you\b|me\b|name\b)[a-z0-9_.-]+/i], ['macOS/Windows user path', /(\/Users\/|C:\\Users\\)[^\/\\\s'"]+/i],
  ['"cyberdeck" as a user, host or node name', /cyberdeck/i], ['owner name or handle', new RegExp(OWNER.join('|') + '|venuspcs', 'i')],
  ['machine id / uuid', /\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b/i],
  ['LAN IP address', /\b(192\.168|10\.\d{1,3}|172\.(1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b/],
  ['email address', /\b[\w.+-]+@(?!example\.)[\w-]+\.(com|net|org|io|dev)\b/i],
  ['payment or sponsor link', /paypal\.com|github\.com\/sponsors|buymeacoffee|patreon\.com/i],
  ['secret / token', /\b(sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|xox[bp]-[A-Za-z0-9-]{10,})\b|BEGIN [A-Z ]*PRIVATE KEY|(password|passwd|secret|api[_-]?key|token)['"]?\s*[:=]\s*['"][^'"\s]{12,}['"]/i],
]
const hits = []
const walk = d => { for (const e of fs.readdirSync(d, { withFileTypes: true })) { const p = path.join(d, e.name); if (e.isDirectory()) { if (!SKIP_DIR.has(e.name)) walk(p) } else scan(p) } }
function scan(p) {
  const rel = path.relative(ROOT, p); if (rel === SELF || BIN.test(p)) return
  let txt; try { txt = fs.readFileSync(p, 'utf8') } catch { return }; if (txt.includes('\0')) return
  txt.split('\n').forEach((line, i) => { let l = line; for (const a of ALLOW) l = l.replace(a, ''); for (const [why, re] of RULES) if (re.test(l)) hits.push(`${rel}:${i + 1}: ${why}: ${line.trim().slice(0, 110)}`) })
}
walk(ROOT)
if (hits.length) { console.error('SCRUB FAILED: personal or machine-specific data found:\n' + hits.join('\n')); process.exit(1) }
console.log('PASS scrub (no usernames, home paths, machine ids, hostnames, LAN IPs, handles or secrets in the shipped tree)')
