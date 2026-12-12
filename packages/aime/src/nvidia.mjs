// 2.0.1: read an NVIDIA card without nvidia-smi. The kernel driver lists each card in /proc/driver/nvidia,
// and the memory size comes from the card model when no tool can report it.
import fs from 'node:fs'
import path from 'node:path'

const TABLE = [
  [/RTX\s*5090/i, 32], [/RTX\s*5080/i, 16], [/RTX\s*5070\s*Ti/i, 16], [/RTX\s*5070/i, 12], [/RTX\s*5060\s*Ti/i, 16], [/RTX\s*5060/i, 8],
  [/RTX\s*4090/i, 24], [/RTX\s*4080/i, 16], [/RTX\s*4070\s*Ti\s*Super/i, 16], [/RTX\s*4070/i, 12], [/RTX\s*4060\s*Ti/i, 8], [/RTX\s*4060/i, 8],
  [/RTX\s*3090/i, 24], [/RTX\s*3080\s*Ti/i, 12], [/RTX\s*3080/i, 10], [/RTX\s*3070/i, 8], [/RTX\s*3060\s*Ti/i, 8], [/RTX\s*3060/i, 12], [/RTX\s*3050/i, 8],
  [/RTX\s*2080\s*Ti/i, 11], [/RTX\s*20[6-8]0\s*Super/i, 8], [/RTX\s*20[78]0/i, 8], [/RTX\s*2060/i, 6],
  [/GTX\s*1080\s*Ti/i, 11], [/GTX\s*10[78]0/i, 8], [/GTX\s*(1660|1060)/i, 6], [/GTX\s*1650/i, 4],
]
export function vramFromName(name) {
  for (const [re, gb] of TABLE) if (re.test(name || '')) return gb
  return 0
}
export function procNvidiaGpus(root = process.env.AIME_NVIDIA_PROC || '/proc/driver/nvidia/gpus') {
  let ids = []
  try { ids = fs.readdirSync(root) } catch { return [] }
  return ids.map(id => {
    let t = ''
    try { t = fs.readFileSync(path.join(root, id, 'information'), 'utf8') } catch { /* unreadable */ }
    const name = ((t.match(/^Model:\s*(.+)$/m) || [])[1] || '').trim()
    return { bus: id, name, vramGB: vramFromName(name) }
  }).filter(g => g.name)
}
// true when /sys lists an NVIDIA (0x10de) card; unknown keeps the old behaviour (probe anyway)
export function hasNvidiaCard(drm = process.env.AIME_DRM_ROOT || '/sys/class/drm') {
  try {
    const cards = fs.readdirSync(drm).filter(n => /^card\d+$/.test(n))
    if (!cards.length) return true
    return cards.some(n => {
      try { return fs.readFileSync(path.join(drm, n, 'device', 'vendor'), 'utf8').trim() === '0x10de' } catch { return false }
    })
  } catch { return true }
}
