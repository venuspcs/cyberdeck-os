// Hardware profile, opt-in stress check, and thermal guard. No root, no sudo.
// Sensor reads are injectable so tests never touch a real GPU.
import { hasNvidiaCard } from './nvidia.mjs'
import fs from 'node:fs'
import path from 'node:path'
import { spawnSync } from 'node:child_process'
import { hostCmd } from './deps.mjs'

export const CHECK_TIERS = [
  { id: 'cpu', ms: 90_000 },
  { id: 'ram', ms: 120_000 },
  { id: 'gpu-2k', ms: 90_000, context: 2048, batch: 128 },
  { id: 'gpu-8k', ms: 90_000, context: 8192, batch: 512 },
  { id: 'gpu-16k', ms: 120_000, context: 16384, batch: 1024 },
]

const GPU_QUERY = ['--query-gpu=name,memory.total,memory.free,pcie.link.gen.current,pcie.link.width.current,power.limit,temperature.gpu,clocks.sm,clocks_throttle_reasons.active', '--format=csv,noheader,nounits']

export function cpuFromProc(text) {
  const model = (String(text || '').match(/^model name\s*:\s*(.+)$/m) || [])[1] || ''
  const threads = (String(text || '').match(/^processor\s*:/gm) || []).length
  return { model: model.trim(), threads }
}

export function ramFromMeminfo(text) {
  const kb = name => {
    const m = String(text || '').match(new RegExp(`^${name}:\\s+(\\d+)`, 'm'))
    return m ? Number(m[1]) / 1048576 : 0
  }
  return { totalGB: +kb('MemTotal').toFixed(1), availGB: +kb('MemAvailable').toFixed(1) }
}

export function swapFromProc(text) {
  const rows = String(text || '').split('\n').slice(1).map(l => l.trim()).filter(Boolean)
  const zram = rows.some(l => /^\/dev\/zram\d+/.test(l))
  let totalGB = 0
  for (const row of rows) {
    const kb = Number(row.split(/\s+/)[2])
    if (kb) totalGB += kb / 1048576
  }
  return { present: rows.length > 0, zram, totalGB: +totalGB.toFixed(1) }
}

export function tempsFromHwmon(entries) {
  let cpuC = null
  for (const entry of entries || []) {
    const name = String(entry.name || '')
    if (!/k10temp|coretemp|zenpower|cpu/i.test(name)) continue
    const values = Object.entries(entry.temps || {}).map(([, v]) => Number(v)).filter(n => n > 0)
    if (values.length) cpuC = Math.max(...values) / (values[0] > 1000 ? 1000 : 1)
  }
  return { cpuC: cpuC == null ? null : +cpuC.toFixed(1) }
}

export function nvidiaFromCsv(text) {
  const line = String(text || '').split('\n').map(l => l.trim()).find(Boolean)
  if (!line) return null
  const bits = line.split(',').map(s => s.trim())
  const num = i => {
    const m = String(bits[i] || '').match(/(\d+(?:\.\d+)?)/)
    return m ? Number(m[1]) : 0
  }
  return {
    vendor: 'nvidia',
    model: bits[0] || '',
    vramTotalGB: +(num(1) / 1024).toFixed(1),
    vramFreeGB: +(num(2) / 1024).toFixed(1),
    pcie: bits[3] && bits[4] ? `Gen${bits[3]} x${bits[4]}` : '',
    powerLimitW: num(5),
    tempC: num(6) || null,
    smClock: num(7),
    throttling: /1|active/i.test(bits[8] || ''),
  }
}

export function amdFromSysfs(card) {
  if (!card) return null
  const gb = n => +((Number(n) || 0) / (1024 ** 3)).toFixed(1)
  const vramFree = Math.max(0, (card.vramTotal || 0) - (card.vramUsed || 0))
  const gttFree = Math.max(0, (card.gttTotal || 0) - (card.gttUsed || 0))
  // A card with no dedicated VRAM keeps its usable memory in GTT. Report that pool.
  const shared = !card.discrete || !(card.vramTotal > 0)
  const free = shared ? Math.max(vramFree, gttFree) : vramFree
  const total = shared ? (vramFree >= gttFree ? (card.vramTotal || card.gttTotal || 0) : (card.gttTotal || 0)) : (card.vramTotal || 0)
  return {
    vendor: 'amd',
    model: card.model || (card.discrete ? 'AMD GPU' : 'AMD APU'),
    vramTotalGB: gb(total),
    vramFreeGB: gb(free),
    gttFreeGB: gb(gttFree),
    discrete: !!card.discrete,
    pcie: card.pcie || '',
    powerLimitW: Number(card.powerCapW) || 0,
    tempC: card.tempC == null ? null : +Number(card.tempC).toFixed(1),
  }
}

export function buildProfile(src = {}) {
  const cpu = cpuFromProc(src.cpuinfo)
  const ram = ramFromMeminfo(src.meminfo)
  const swap = swapFromProc(src.swaps)
  const temps = tempsFromHwmon(src.hwmon)
  const nvidia = nvidiaFromCsv(src.nvidiaCsv)
  const amd = amdFromSysfs(src.amd)
  const gpus = [nvidia, amd].filter(Boolean)
  if (nvidia?.tempC) temps.gpuC = nvidia.tempC
  else if (amd?.tempC) temps.gpuC = amd.tempC
  return {
    capturedAt: src.now || Date.now(),
    cpu,
    ram,
    swap,
    gpus,
    temps,
    limits: src.limits || null,
    uncleanTier: src.uncleanTier || null,
  }
}

export function verifyBuffer(bytes, pattern) {
  if (!bytes || typeof bytes.length !== 'number') return false
  for (let i = 0; i < bytes.length; i++) if (bytes[i] !== pattern) return false
  return true
}

export function limitsFrom(passed) {
  const gpu = (passed || []).filter(id => String(id).startsWith('gpu'))
  if (gpu.includes('gpu-16k')) return { maxVramFraction: 0.9, maxParallelModels: 2, maxContext: 16384 }
  if (gpu.includes('gpu-8k')) return { maxVramFraction: 0.75, maxParallelModels: 1, maxContext: 8192 }
  if (gpu.includes('gpu-2k')) return { maxVramFraction: 0.6, maxParallelModels: 1, maxContext: 2048 }
  return { maxVramFraction: 0.5, maxParallelModels: 1, maxContext: 2048 }
}

export function unsafeAfterCrash(tier) {
  const idx = CHECK_TIERS.findIndex(t => t.id === tier)
  const passed = idx > 0 ? CHECK_TIERS.slice(0, idx).map(t => t.id) : []
  return { uncleanTier: tier || 'cpu', limits: limitsFrom(passed), unsafe: true }
}

export function openCheck(now) {
  return { tierIndex: 0, tierStarted: now, passed: [], aborted: null, done: false, ramVerified: false }
}

export function stepCheck(state, reading, now) {
  const tier = CHECK_TIERS[state.tierIndex] || CHECK_TIERS[CHECK_TIERS.length - 1]
  const reasons = []
  if ((reading.cpuC ?? 0) > 95) reasons.push('cpu over 95C')
  if ((reading.gpuC ?? 0) > 85) reasons.push('gpu over 85C')
  if (reading.xid) reasons.push('NVRM Xid')
  if (reading.verifyOk === false) reasons.push('verify error')
  if (reading.throttling) reasons.push('throttling')
  const line = `${now} ${tier.id} cpu=${reading.cpuC ?? '-'} gpu=${reading.gpuC ?? '-'} power=${reading.powerW ?? '-'} clock=${reading.smClock ?? '-'} ${reasons.join(',') || 'ok'}`
  if (reasons.length) return { ...state, aborted: { tier: tier.id, reasons }, line, done: true }
  if (reading.skip) {
    const next = state.tierIndex + 1
    if (next >= CHECK_TIERS.length) return { ...state, line, done: true, limits: limitsFrom(state.passed) }
    return { ...state, tierIndex: next, tierStarted: now, line, done: false }
  }
  if (now - state.tierStarted >= tier.ms) {
    const passed = [...state.passed, tier.id]
    const next = state.tierIndex + 1
    if (next >= CHECK_TIERS.length) return { ...state, passed, line, done: true, limits: limitsFrom(passed) }
    return { ...state, passed, tierIndex: next, tierStarted: now, line, done: false }
  }
  return { ...state, line, done: false }
}

export function thermalGuard(history, sample) {
  const next = [...(history || []), sample].filter(s => sample.t - s.t <= 20000)
  const hot = next.filter(s => (s.cpuC ?? 0) > 90 || (s.gpuC ?? 0) > 83)
  const span = hot.length >= 2 ? hot[hot.length - 1].t - hot[0].t : 0
  return { history: next, pause: span >= 10000, parallelism: span >= 10000 ? 1 : null }
}

export function openLog(file, fsImpl = fs) {
  fsImpl.mkdirSync(path.dirname(file), { recursive: true })
  const fd = fsImpl.openSync(file, 'a')
  return {
    write(line) {
      fsImpl.writeSync(fd, line.endsWith('\n') ? line : line + '\n')
      fsImpl.fsyncSync(fd)
    },
    close() { try { fsImpl.closeSync(fd) } catch { /* already closed */ } },
  }
}

function readText(file) {
  try { return fs.readFileSync(file, 'utf8') } catch { return '' }
}

function runNvidia() {
  if (!hasNvidiaCard()) return ''   // 2.0.1: no NVIDIA card, no nvidia-smi spawn
  try {
    const [cmd, args] = hostCmd('nvidia-smi', GPU_QUERY)
    const r = spawnSync(cmd, args, { timeout: 4000, encoding: 'utf8' })
    if (r.status === 0 && r.stdout) return r.stdout
  } catch { /* no nvidia tool */ }
  return ''
}

function readAmdCard() {
  let cards = []
  const root = process.env.AIME_DRM_ROOT || '/sys/class/drm'
  try { cards = fs.readdirSync(root).filter(n => /^card\d+$/.test(n)) } catch { return null }
  const num = p => { try { return Number(fs.readFileSync(p, 'utf8')) } catch { return 0 } }
  const text = p => { try { return fs.readFileSync(p, 'utf8').trim() } catch { return '' } }
  for (const card of cards) {
    const dev = path.join(root, card, 'device')
    const vramTotal = num(`${dev}/mem_info_vram_total`)
    const gttTotal = num(`${dev}/mem_info_gtt_total`)
    if (!vramTotal && !gttTotal) continue
    let tempC = null
    let powerCapW = 0
    try {
      for (const hm of fs.readdirSync(`${dev}/hwmon`)) {
        const milli = num(`${dev}/hwmon/${hm}/temp1_input`)
        if (milli) tempC = milli / 1000
        const cap = num(`${dev}/hwmon/${hm}/power1_cap`)
        if (cap) powerCapW = cap > 1000 ? cap / 1000000 : cap
      }
    } catch { /* hwmon is optional */ }
    const speed = text(`${dev}/current_link_speed`)
    const width = text(`${dev}/current_link_width`)
    return {
      model: text(`${dev}/product_name`) || '',
      discrete: vramTotal > 0,
      vramTotal, vramUsed: num(`${dev}/mem_info_vram_used`),
      gttTotal, gttUsed: num(`${dev}/mem_info_gtt_used`),
      pcie: speed && width ? `${speed} x${width}` : '',
      powerCapW, tempC,
    }
  }
  return null
}

function readHwmon() {
  const out = []
  let dirs = []
  try { dirs = fs.readdirSync('/sys/class/hwmon') } catch { return out }
  for (const dir of dirs) {
    const base = `/sys/class/hwmon/${dir}`
    const name = readText(`${base}/name`).trim()
    const temps = {}
    try {
      for (const file of fs.readdirSync(base)) {
        if (/^temp\d+_input$/.test(file)) temps[file] = readText(`${base}/${file}`).trim()
      }
    } catch { /* unreadable chip */ }
    out.push({ name, temps })
  }
  return out
}

export function readMachine() {
  return buildProfile({
    cpuinfo: readText('/proc/cpuinfo'),
    meminfo: readText('/proc/meminfo'),
    swaps: readText('/proc/swaps'),
    nvidiaCsv: runNvidia(),
    amd: readAmdCard(),
    hwmon: readHwmon(),
    now: Date.now(),
  })
}

export function readSwap() {
  return swapFromProc(readText('/proc/swaps'))
}

export function applyLiveSwap(profile, swap) {
  return { ...(profile || {}), swap: swap || { present: false, zram: false, totalGB: 0 } }
}

export function refreshVolatile(profile, fresh) {
  if (!fresh) return profile || null
  return {
    ...(profile || {}),
    temps: fresh.temps ?? profile?.temps,
    gpus: fresh.gpus ?? profile?.gpus,
    ram: fresh.ram ?? profile?.ram,
    swap: fresh.swap ?? profile?.swap,
  }
}

export function profileText(profile) {
  if (!profile) return 'Hardware profile has not been taken yet.'
  const gpu = profile.gpus?.[0]
  const lines = []
  if (profile.cpu?.model) lines.push(`CPU ${profile.cpu.model} (${profile.cpu.threads || '?'} threads)`)
  if (profile.ram) lines.push(`RAM ${profile.ram.totalGB} GB, ${profile.ram.availGB} GB free`)
  if (profile.swap) lines.push(profile.swap.present ? `Swap ${profile.swap.totalGB} GB${profile.swap.zram ? ' including zram' : ''}` : 'No swap or zram')
  lines.push(gpu ? `GPU ${gpu.vendor} ${gpu.model}, ${gpu.vramTotalGB} GB VRAM, ${gpu.vramFreeGB} GB free${gpu.pcie ? ', ' + gpu.pcie : ''}${gpu.powerLimitW ? ', ' + gpu.powerLimitW + ' W' : ''}` : 'No GPU reported')
  if (profile.temps) lines.push(`Temps CPU ${profile.temps.cpuC ?? '-'}°C, GPU ${profile.temps.gpuC ?? '-'}°C`)
  if (profile.limits) lines.push(`Safe limits: ${Math.round(profile.limits.maxVramFraction * 100)}% of VRAM, ${profile.limits.maxParallelModels} model${profile.limits.maxParallelModels === 1 ? '' : 's'} at a time, context ${profile.limits.maxContext}`)
  if (profile.uncleanTier) lines.push(`The last hardware check stopped during ${profile.uncleanTier}. That tier is marked unsafe.`)
  return lines.join('\n')
}

export function allocateAndVerify(bytes = 64 * 1024 * 1024) {
  const size = Math.max(0, Math.min(bytes, 512 * 1024 * 1024))
  const buf = Buffer.alloc(size, 0x5a)
  return verifyBuffer(buf, 0x5a)
}
