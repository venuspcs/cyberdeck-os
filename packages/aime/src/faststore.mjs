// 2.5.0: Fast storage. Finds NVMe, SSD and Intel Optane drives, plans how a big model runs
// (all in VRAM, split with RAM, or streamed from a fast drive with MoE experts left on disk), and keeps
// chat/prompt caches on the fastest drive so they reload quickly. Read-only probing; no root.
import fs from 'node:fs'; import path from 'node:path'; import zlib from 'node:zlib'

export const SPEED = { optane: 4, nvme: 3, ssd: 2, hdd: 1, other: 0 }
const OPTANE = /optane|\bMEMPEK|SSDPE21|SSDPED1|SSDPEL1|900P|905P|P4800X|P5800X|H10|H20/i

export function classifyDrive({ name = '', rotational = false, transport = '', model = '' }) {
  if (OPTANE.test(model)) return 'optane'
  if (/^nvme/.test(name) || transport === 'nvme') return 'nvme'
  if (rotational) return 'hdd'
  if (/^(sd|vd|xvd|mmcblk)/.test(name)) return 'ssd'
  return 'other'
}

const rd = f => { try { return fs.readFileSync(f, 'utf8').trim() } catch { return '' } }

export function baseDevice(dev) {
  const n = path.basename(String(dev))
  if (/^nvme\d+n\d+p\d+$/.test(n) || /^mmcblk\d+p\d+$/.test(n)) return n.replace(/p\d+$/, '')
  if (/^(sd|vd|xvd)[a-z]+\d+$/.test(n)) return n.replace(/\d+$/, '')
  return n
}

export function listDrives({ sys = '/sys/block', mounts = '/proc/mounts' } = {}) {
  let names = []; try { names = fs.readdirSync(sys) } catch { return [] }
  const mtext = rd(mounts)
  const byDev = {}
  for (const line of mtext.split('\n')) {
    const [dev, mnt, type] = line.split(' '); if (!dev?.startsWith('/dev/')) continue
    let b = baseDevice(dev)
    if (/^dm-\d+$/.test(b) || dev.startsWith('/dev/mapper/')) {
      // device-mapper (LUKS, LVM): follow to the real disk
      let dm = b; if (dev.startsWith('/dev/mapper/')) { try { dm = path.basename(fs.realpathSync(dev)) } catch {} }
      try { const sl = fs.readdirSync(path.join(sys, dm, 'slaves')); if (sl[0]) b = baseDevice(sl[0]) } catch {}
    }
    ;(byDev[b] ||= []).push({ mount: mnt.replace(/\\040/g, ' '), type })
  }
  const out = []
  for (const name of names) {
    if (/^(loop|ram|zram|dm-|sr|md|fd)/.test(name)) continue
    const rotational = rd(path.join(sys, name, 'queue', 'rotational')) === '1'
    const model = (rd(path.join(sys, name, 'device', 'model')) || rd(path.join(sys, name, 'device', 'name'))).replace(/\s+/g, ' ')
    const transport = name.startsWith('nvme') ? 'nvme' : ''
    const sizeGB = +((+rd(path.join(sys, name, 'size')) || 0) * 512 / 1e9).toFixed(0)
    const removable = rd(path.join(sys, name, 'removable')) === '1'
    const kind = classifyDrive({ name, rotational, transport, model })
    out.push({ name, kind, model, sizeGB, rotational, removable, speed: SPEED[kind], mounts: byDev[name] || [] })
  }
  return out.sort((a, b) => b.speed - a.speed || b.sizeGB - a.sizeGB)
}

export function fastestDrive(drives) { return (drives || []).filter(d => d.mounts.length && !d.removable).sort((a, b) => b.speed - a.speed)[0] || null }

export function driveForPath(p, drives) {
  let best = null, len = -1
  for (const d of drives || []) for (const m of d.mounts) {
    const mp = m.mount.endsWith('/') ? m.mount : m.mount + '/'
    if ((String(p) + '/').startsWith(mp) && mp.length > len) { best = d; len = mp.length }
  }
  return best
}

// How a model should run on this machine. sizeGB = file size; activeGB = weights used per token (MoE only).
export function planModel({ sizeGB, activeGB = null, moe = false, ramGB = 0, vramGB = 0, drive = 'nvme', kvGB = 1.5, marginGB = 2, cacheDir = '' } = {}) {
  const notes = [], llamaArgs = [], ollama = { use_mmap: true }
  const fast = (SPEED[drive] ?? 0) >= SPEED.ssd
  const mem = Math.max(0, ramGB - marginGB)
  let mode
  if (sizeGB + kvGB <= vramGB) { mode = 'gpu'; llamaArgs.push('-ngl', '999') }
  else if (sizeGB + kvGB <= vramGB + mem) {
    mode = 'split'
    const frac = vramGB > 0 ? Math.max(0, Math.min(1, (vramGB - kvGB) / sizeGB)) : 0
    llamaArgs.push('-ngl', String(Math.round(frac * 100)) + '%')
    ollama.num_gpu_fraction = +frac.toFixed(2)
    notes.push('Part of the model runs on the GPU, the rest in system RAM.')
  } else if (moe && activeGB && fast && activeGB + kvGB <= vramGB + mem) {
    mode = 'moe-stream'
    // Shared layers and attention on the GPU; expert weights memory-mapped from the drive. The OS page cache
    // keeps the experts that are used most (hot experts) in RAM; cold experts stay on disk until needed.
    llamaArgs.push('-ngl', '999', '-ot', '\\.ffn_.*_exps\\.=CPU', '--no-mlock')
    notes.push('Mixture-of-experts: hot experts stay in RAM, the rest stream from the ' + drive + ' drive.')
    if (drive === 'hdd') notes.push('A spinning drive is too slow for this.')
    if (drive !== 'optane') notes.push('Intel Optane gives the best speed for streamed experts (low latency random reads).')
  } else if (fast && sizeGB <= (vramGB + mem) * 2.5) {
    mode = 'mmap-stream'
    llamaArgs.push('-ngl', String(Math.max(0, Math.floor(vramGB))), '--no-mlock')
    notes.push('Dense model larger than memory: it streams from the drive and will be slow (often under 1 token/s).')
  } else {
    mode = 'too-big'
    notes.push(fast ? 'Too big for this machine even when streamed. Pick a smaller version or let a peer run it.' : 'Too big for memory, and the model folder is not on a fast drive (NVMe, SSD or Optane).')
  }
  if (cacheDir && mode !== 'too-big') llamaArgs.push('--slot-save-path', cacheDir, '--cache-reuse', '256')
  return { mode, runs: mode !== 'too-big', slow: mode === 'mmap-stream', notes, llamaArgs, ollama }
}

// MoE sizes from a model name like "qwen3:30b-a3b" or "Qwen4-35B-A3B": total and active billions.
export function moeFromName(name) {
  const m = String(name || '').match(/(\d+(?:\.\d+)?)b[-_:]?a(\d+(?:\.\d+)?)b/i)
  return m ? { totalB: +m[1], activeB: +m[2] } : null
}

// 2.6.0: cache tier. An Intel Optane drive becomes its own cache tier when AIME can write to it (a folder the
// user picked, or a writable Optane mount); otherwise the fastest writable drive holds the cache.
export function cacheTier(cfg, drives, dataDir, writable = p => { try { fs.mkdirSync(p, { recursive: true }); fs.accessSync(p, fs.constants.W_OK); return true } catch { return false } }) {
  if (cfg?.storage?.optaneDir && writable(cfg.storage.optaneDir)) return { tier: 'optane', dir: path.join(cfg.storage.optaneDir, 'aime-cache') }
  for (const d of (drives || []).filter(x => x.kind === 'optane')) for (const m of d.mounts) { const p = path.join(m.mount, 'aime-cache'); if (writable(p)) return { tier: 'optane', dir: p } }
  if (cfg?.storage?.cacheDir) return { tier: 'custom', dir: cfg.storage.cacheDir }
  const own = driveForPath(dataDir, drives)
  return { tier: own?.kind || 'disk', dir: path.join(dataDir, 'cache', 'chats') }
}

// ---- chat / prompt cache on disk
export function cacheDirFor(cfg, drives, dataDir) {
  if (cfg?.storage?.cacheDir) return cfg.storage.cacheDir
  return path.join(dataDir, 'cache', 'chats')
}
const safeId = id => String(id || '').replace(/[^A-Za-z0-9._-]/g, '_').slice(0, 80) || 'chat'
export function saveChat(dir, id, data) {
  fs.mkdirSync(dir, { recursive: true })
  const f = path.join(dir, safeId(id) + '.json.gz'), tmp = f + '.tmp'
  fs.writeFileSync(tmp, zlib.gzipSync(JSON.stringify({ ...data, savedAt: Date.now() }))); fs.renameSync(tmp, f)
  return f
}
export function loadChat(dir, id) {
  try { return JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(dir, safeId(id) + '.json.gz'))).toString('utf8')) } catch { return null }
}
// 2.8.3: count every file under a folder (or one file), recursively. Links are counted as links, never followed.
export function treeStats(p, depth = 0) {
  let st; try { st = fs.lstatSync(p) } catch { return { files: 0, bytes: 0 } }
  if (st.isSymbolicLink()) return { files: 0, bytes: 0 }
  if (!st.isDirectory()) return { files: 1, bytes: st.size }
  if (depth > 12) return { files: 0, bytes: 0 }
  let files = 0, bytes = 0; let names = []; try { names = fs.readdirSync(p) } catch {}
  for (const n of names) { const s = treeStats(path.join(p, n), depth + 1); files += s.files; bytes += s.bytes }
  return { files, bytes }
}
export function cacheStats(dir) { return { dir, ...treeStats(dir) } }
// 2.8.3: what AIME really keeps of your chats: saved memory and history, GUI chat state, finished jobs, and the engine's chat cache
export function historyStats(dataDir) {
  const parts = [['Memory and history', ['memory.md', 'memory-history.json']], ['Chat window state', ['gui-state.json']], ['Jobs', ['jobs']], ['Engine chat cache', ['cache']]]
    .map(([name, rel]) => { let files = 0, bytes = 0; for (const r of rel) { const s = treeStats(path.join(dataDir, r)); files += s.files; bytes += s.bytes } return { name, files, bytes } })
  return { dir: dataDir, files: parts.reduce((a, x) => a + x.files, 0), bytes: parts.reduce((a, x) => a + x.bytes, 0), parts }
}
export function pruneCache(dir, maxBytes) {
  let ents = []
  try { ents = fs.readdirSync(dir).filter(f => /\.(json\.gz|bin)$/.test(f)).map(f => { const p = path.join(dir, f); const s = fs.statSync(p); return { p, size: s.size, t: s.mtimeMs } }) } catch { return 0 }
  let total = ents.reduce((a, e) => a + e.size, 0), removed = 0
  for (const e of ents.sort((a, b) => a.t - b.t)) { if (total <= maxBytes) break; try { fs.rmSync(e.p); total -= e.size; removed++ } catch {} }
  return removed
}
export function clearCache(dir) { let n = 0; try { for (const f of fs.readdirSync(dir)) if (/\.(json\.gz|bin)$/.test(f)) { fs.rmSync(path.join(dir, f)); n++ } } catch {} return n }
