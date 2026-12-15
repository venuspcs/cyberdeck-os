// AIME 2.8.6: map labels + town search, GPS "you are here", Team file edits (approve/undo), shared Team tasks, bot image step, weekly security check.
import fs from 'node:fs'; import path from 'node:path'; import net from 'node:net'; import crypto from 'node:crypto'; import { execFileSync } from 'node:child_process'

const readJson = (f, d) => { try { return JSON.parse(fs.readFileSync(f, 'utf8')) } catch { return d } }
const writeJson = (f, v) => { fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f + '.tmp', JSON.stringify(v, null, 1), { mode: 0o600 }); fs.chmodSync(f + '.tmp', 0o600); fs.renameSync(f + '.tmp', f) }   // 2.8.7: team edits, shared tasks and LAN scan results are private
const uid = () => crypto.randomBytes(8).toString('hex')

// ---------------- Map labels and town search
export function glyphPath(fontsDir, fontstack, range) {
  const f = String(fontstack || '').split(',')[0].trim(); const r = String(range || '')
  if (!/^[\w \-]{1,60}$/.test(f) || !/^\d{1,5}-\d{1,5}$/.test(r)) return ''
  return path.join(fontsDir, f, r + '.pbf')
}
const fold = s => String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim()
// GeoNames cities1000.txt: 1 name, 2 asciiname, 3 alternatenames, 4 lat, 5 lon, 8 country, 10 admin1, 14 population
export function searchPlaces(txt, q, { bbox = null, max = 12 } = {}) {
  const nq = fold(q); if (!nq) return []
  const out = []
  for (const line of String(txt || '').split('\n')) {
    const c = line.split('\t'); if (c.length < 15) continue
    const names = [c[1], c[2], ...(c[3] ? c[3].split(',') : [])].map(fold)
    let score = 0
    if (names.some(n => n === nq)) score = 3; else if (fold(c[1]).startsWith(nq) || fold(c[2]).startsWith(nq)) score = 2; else if (names.some(n => n.startsWith(nq))) score = 1
    if (!score) continue
    const lat = +c[4], lon = +c[5]; const inMap = bbox ? lon >= bbox[0] && lon <= bbox[2] && lat >= bbox[1] && lat <= bbox[3] : false
    out.push({ name: c[1], country: c[8], admin: c[10] || '', lat, lon, population: +c[14] || 0, score, inMap })
  }
  out.sort((a, b) => (b.inMap - a.inMap) || (b.score - a.score) || (b.population - a.population))
  return out.slice(0, max).map(({ score, ...x }) => x)
}
export function placesText(addonDir) {
  try { const f = fs.readdirSync(addonDir).find(n => n.endsWith('.txt')); return f ? fs.readFileSync(path.join(addonDir, f), 'utf8') : '' } catch { return '' }
}

// ---------------- GPS
export function parseNmea(line) {
  const s = String(line || '').trim(); const star = s.indexOf('*'); const body = star > 0 ? s.slice(0, star) : s
  const f = body.split(',')
  const dm = (v, hemi) => { if (!v) return null; const x = +v; const d = Math.floor(x / 100); const m = x - d * 100; const r = d + m / 60; return hemi === 'S' || hemi === 'W' ? -r : r }
  if (/^\$G[NPLA]GGA$/.test(f[0])) { if (+f[6] === 0) return null; const lat = dm(f[2], f[3]), lon = dm(f[4], f[5]); return lat == null || lon == null ? null : { lat, lon, sats: +f[7] || 0, alt: f[9] ? +f[9] : null } }
  if (/^\$G[NPLA]RMC$/.test(f[0])) { if (f[2] !== 'A') return null; const lat = dm(f[3], f[4]), lon = dm(f[5], f[6]); return lat == null || lon == null ? null : { lat, lon, speed: f[7] ? +f[7] : null } }
  return null
}
function gpsdFix(timeout = 4000) {
  return new Promise(ok => {
    const s = net.connect({ host: '127.0.0.1', port: 2947 }); let buf = '', done = false, seen = false, devices = null, watching = false
    const fin = v => { if (done) return; done = true; try { s.destroy() } catch {} ok(v) }
    const noDev = () => fin({ source: 'gpsd', devices: 0, fix: null })
    s.setTimeout(timeout, () => { if (devices === 0) return noDev(); fin(seen && watching ? { source: 'gpsd', devices, fix: null } : null) })
    s.once('error', () => fin(null))
    s.once('connect', () => { seen = true; s.write('?DEVICES;\n') })
    s.on('data', d => {
      buf += d; const lines = buf.split('\n'); buf = lines.pop()
      for (const l of lines) {
        let j; try { j = JSON.parse(l) } catch { continue }
        if (j.class === 'DEVICES' && Array.isArray(j.devices)) {
          devices = j.devices.length
          if (devices === 0) return noDev()
          if (!watching) { watching = true; s.write('?WATCH={"enable":true,"json":true};\n') }
        } else if (j.class === 'DEVICE' && devices === null) { devices = 1 }
        if (j.class === 'TPV' && j.mode >= 2 && Number.isFinite(j.lat)) return fin({ source: 'gpsd', devices: devices ?? 1, fix: { lat: j.lat, lon: j.lon, alt: j.alt ?? null } })
      }
    })
    s.on('close', () => { if (devices === 0) return noDev(); fin(seen && watching ? { source: 'gpsd', devices, fix: null } : null) })
  })
}
export async function gpsRead({ hostRun, timeout = 4000 } = {}) {
  const g = await gpsdFix(timeout)
  if (g && g.fix) return { found: true, source: 'gpsd', ...g.fix }
  const gpsdEmpty = !!g && g.devices === 0   // 2.8.7: gpsd running with no GPS device is not a GPS
  let devs = []
  try { const r = hostRun('sh', ['-c', 'ls -1 /dev/ttyACM* /dev/ttyUSB* 2>/dev/null'], { timeout: 4000 }); if (r.ok) devs = r.out.split('\n').map(x => x.trim()).filter(x => /^\/dev\/tty(ACM|USB)\d+$/.test(x)).slice(0, 4) } catch {}
  for (const d of devs) {
    try { const r = hostRun('sh', ['-c', 'timeout 4 head -c 4000 ' + d + ' 2>/dev/null'], { timeout: 7000 }); for (const l of String(r.out || '').split(/\r?\n/)) { const fx = parseNmea(l); if (fx) return { found: true, source: d, ...fx } } } catch {}
  }
  if ((g && !gpsdEmpty) || devs.length) return { found: true, fix: false, source: g ? 'gpsd' : devs[0], message: 'GPS found, no fix yet (it may need a clear view of the sky).' }
  return { found: false, message: 'No GPS found (no gpsd on this computer and no USB GPS).' }
}

// ---------------- Team file edits
export function safeJoin(root, rel) {
  const r = String(rel || '').replace(/\\/g, '/').trim()
  if (!r || r.startsWith('/') || r.split('/').some(p => p === '..' || p === '') || r.includes('\0') || r.length > 300) throw new Error('file path must be inside the project folder: ' + rel)
  const full = path.resolve(root, r); const rr = path.resolve(root)
  if (!full.startsWith(rr + path.sep)) throw new Error('file path must be inside the project folder: ' + rel)
  let p = full; while (p.length > rr.length) { try { if (fs.lstatSync(p).isSymbolicLink()) throw new Error('links are not allowed: ' + rel) } catch (e) { if (e.code !== 'ENOENT') throw e } p = path.dirname(p) }
  return full
}
export function listProjectFiles(root, max = 300) {
  const out = []
  const walk = (d, depth) => { if (depth > 6 || out.length >= max) return; let es = []; try { es = fs.readdirSync(d, { withFileTypes: true }) } catch {} for (const e of es) { if (e.name.startsWith('.') || e.name === 'node_modules') continue; const p = path.join(d, e.name); if (e.isDirectory()) walk(p, depth + 1); else if (e.isFile()) out.push(path.relative(root, p)) } }
  walk(root, 0); return out
}
export function parseEdits(text) {
  const t = String(text || ''); const m = t.match(/\[[\s\S]*\]/); if (!m) return []
  try { const a = JSON.parse(m[0]); return (Array.isArray(a) ? a : []).filter(x => x && typeof x.path === 'string' && typeof x.content === 'string').slice(0, 10).map(x => ({ path: x.path, content: x.content.slice(0, 200000) })) } catch { return [] }
}
export function lineDiff(a, b) {
  const A = String(a ?? '').split('\n'), B = String(b ?? '').split('\n'); const out = []
  const n = A.length, m = B.length
  if (n * m > 4e6) return ['--- old (' + n + ' lines)', '+++ new (' + m + ' lines)', ...B.map(x => '+' + x)].join('\n')
  const dp = Array.from({ length: n + 1 }, () => new Uint32Array(m + 1))
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) dp[i][j] = A[i] === B[j] ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1])
  let i = 0, j = 0
  while (i < n && j < m) { if (A[i] === B[j]) { out.push(' ' + A[i]); i++; j++ } else if (dp[i + 1][j] >= dp[i][j + 1]) out.push('-' + A[i++]); else out.push('+' + B[j++]) }
  while (i < n) out.push('-' + A[i++]); while (j < m) out.push('+' + B[j++])
  return out.join('\n')
}
export class EditStore {
  constructor(dir) { this.file = path.join(dir, 'team-edits.json') }
  all() { return readJson(this.file, []) }
  save(a) { writeJson(this.file, a.slice(-200)) }
  propose(root, task, edits) {
    const a = this.all(); const made = []
    for (const e of edits) {
      let full; try { full = safeJoin(root, e.path) } catch (err) { made.push({ id: '', path: e.path, status: 'rejected', error: err.message }); continue }
      let before = null; try { before = fs.readFileSync(full, 'utf8') } catch {}
      const p = { id: uid(), root, task: String(task).slice(0, 500), path: e.path, before, after: e.content, diff: lineDiff(before ?? '', e.content), status: 'pending', when: new Date().toISOString() }
      a.push(p); made.push({ id: p.id, path: p.path, status: p.status, isNew: before == null, diff: p.diff })
    }
    this.save(a); return made
  }
  approve(id) {
    const a = this.all(); const p = a.find(x => x.id === id); if (!p) throw new Error('no such edit'); if (p.status !== 'pending') throw new Error('this edit is ' + p.status)
    const full = safeJoin(p.root, p.path); let now = null; try { now = fs.readFileSync(full, 'utf8') } catch {}
    if ((now ?? null) !== (p.before ?? null)) throw new Error('the file changed since the diff was made; ask the team again')
    fs.mkdirSync(path.dirname(full), { recursive: true }); fs.writeFileSync(full, p.after); p.status = 'applied'; p.appliedAt = new Date().toISOString(); this.save(a); return { id, path: p.path, status: p.status }
  }
  reject(id) { const a = this.all(); const p = a.find(x => x.id === id); if (!p) throw new Error('no such edit'); if (p.status === 'pending') p.status = 'rejected'; this.save(a); return { id, status: p.status } }
  undo(id) {
    const a = this.all(); const p = id ? a.find(x => x.id === id) : [...a].reverse().find(x => x.status === 'applied'); if (!p) throw new Error('nothing to undo'); if (p.status !== 'applied') throw new Error('this edit is ' + p.status)
    const full = safeJoin(p.root, p.path)
    if (p.before == null) fs.rmSync(full, { force: true }); else fs.writeFileSync(full, p.before)
    p.status = 'undone'; this.save(a); return { id: p.id, path: p.path, status: p.status }
  }
  list() { return this.all().map(p => ({ id: p.id, path: p.path, status: p.status, task: p.task, when: p.when, isNew: p.before == null, diff: p.diff, root: p.root })) }
}

// ---------------- Shared Team tasks
export class TeamLog {
  constructor(dir) { this.file = path.join(dir, 'team-shared.json') }
  all() { return readJson(this.file, []) }
  add(rec) { const a = this.all(); a.push({ id: uid(), when: new Date().toISOString(), ...rec }); writeJson(this.file, a.slice(-100)); return a[a.length - 1] }
  list() { return this.all().slice(-30).reverse().map(r => ({ id: r.id, when: r.when, task: r.task, by: r.by, helpers: r.helpers || [], answer: String(r.answer || '').slice(0, 4000) })) }
}

// ---------------- Bot image step
export function wantsImage(text) { return /\b(draw|image|picture|flyer|poster|illustration|logo|sketch|paint)\b/i.test(String(text || '')) }
export function imagePromptFrom(answer, input) { const a = String(answer || '').replace(/[#*_>\x60]/g, ' ').replace(/\s+/g, ' ').trim(); return (a ? a.slice(0, 400) : String(input || '').slice(0, 400)) }

// ---------------- Weekly security check
export class SecuritySchedule {
  constructor(dir, { run, now = () => Date.now() } = {}) { this.file = path.join(dir, 'security-schedule.json'); this.run = run; this.now = now; this.timer = null; this.busy = false }
  state() { return { enabled: false, lan: true, lastRun: 0, lastResult: null, history: [], ...readJson(this.file, {}) } }
  set(patch) { const s = this.state(); if (typeof patch.enabled === 'boolean') s.enabled = patch.enabled; if (typeof patch.lan === 'boolean') s.lan = patch.lan; writeJson(this.file, s); return this.public(s) }
  public(s = this.state()) { return { enabled: s.enabled, lan: s.lan, lastRun: s.lastRun, nextRun: s.enabled ? (s.lastRun ? s.lastRun + 7 * 86400000 : this.now()) : 0, changes: s.lastResult ? s.lastResult.changes : [], history: (s.history || []).slice(-8) } }
  due(s = this.state()) { return s.enabled && this.now() - (s.lastRun || 0) >= 7 * 86400000 }
  start() { if (this.timer) return; this.timer = setInterval(() => { this.tick().catch(() => {}) }, 3600000); this.timer.unref?.(); setTimeout(() => this.tick().catch(() => {}), 60000).unref?.() }
  async tick(force = false) { if (this.busy) return null; if (!force && !this.due()) return null; this.busy = true; try { return await this.runOnce() } finally { this.busy = false } }
  async runOnce() {
    const s = this.state(); const res = await this.run(s.lan !== false)
    const changes = diffScans(s.lastResult && s.lastResult.snapshot, snapshotOf(res))
    s.lastRun = this.now(); s.lastResult = { snapshot: snapshotOf(res), changes, findings: (res.findings || []).length }
    s.history = [...(s.history || []), { when: s.lastRun, changes: changes.length, findings: (res.findings || []).length }].slice(-20)
    writeJson(this.file, s); return { ...this.public(s), changes }
  }
}
export function snapshotOf(res) {
  const o = { local: [], lan: {} }
  for (const l of res.listening || []) if (l.everyone) o.local.push(l.proto + '/' + l.port)
  o.local = [...new Set(o.local)].sort()
  for (const h of res.lan || []) o.lan[h.host] = [...h.open].sort((a, b) => a - b)
  return o
}
export function diffScans(prev, cur) {
  if (!prev) return [{ kind: 'first', text: 'First weekly check saved as the starting point.' }]
  const out = []
  for (const p of cur.local) if (!prev.local.includes(p)) out.push({ kind: 'new-port', text: 'New open port on this computer: ' + p })
  for (const p of prev.local) if (!cur.local.includes(p)) out.push({ kind: 'closed-port', text: 'Port no longer open on this computer: ' + p })
  for (const h of Object.keys(cur.lan)) {
    if (!prev.lan[h]) { out.push({ kind: 'new-device', text: 'New device on your network: ' + h + ' (ports ' + cur.lan[h].join(', ') + ')' }); continue }
    for (const p of cur.lan[h]) if (!prev.lan[h].includes(p)) out.push({ kind: 'new-port', text: h + ' has a new open port: ' + p })
  }
  for (const h of Object.keys(prev.lan)) if (!cur.lan[h]) out.push({ kind: 'gone-device', text: 'Device not seen this time: ' + h })
  return out
}
