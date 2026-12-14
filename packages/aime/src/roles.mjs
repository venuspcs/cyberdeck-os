// 2.5.0: role-based peers. Each AIME advertises its CPU architecture and the job roles it takes, so the
// main AIME can hand small role jobs to small nodes (design target: a 4x Jetson Orin Nano Super ARM64 cluster,
// each node running its own small model). Advisory: the router reports the best role peer; jobs still need the
// normal pairing, remote-jobs switch and approvals.
import os from 'node:os'

export const ROLES = ['coder', 'reviewer', 'tester', 'chat', 'vision', 'library', 'research', 'voice']

export function archInfo(arch = process.arch) {
  return { arch, flatpakArch: arch === 'arm64' ? 'aarch64' : arch === 'x64' ? 'x86_64' : arch }
}

export function roleForTask(text) {
  const t = String(text || '').toLowerCase()
  if (/\b(review|audit|security check)\b/.test(t)) return 'reviewer'
  if (/\b(test|tests|unit test|verify)\b/.test(t)) return 'tester'
  if (/\b(image|photo|picture|screenshot|camera)\b/.test(t)) return 'vision'
  if (/\b(library|ebook|zim|wikipedia|kiwix|offline docs?)\b/.test(t)) return 'library'
  if (/\b(research|summari[sz]e|look up|find out)\b/.test(t)) return 'research'
  if (/\b(code|script|program|app|function|bug|compile|build)\b/.test(t)) return 'coder'
  return 'chat'
}

// Default roles from hardware when the user has not picked any.
export function defaultRoles({ ramGB = os.totalmem() / 1e9, vramGB = 0, arch = process.arch } = {}) {
  if (vramGB >= 8 || ramGB >= 30) return ['coder', 'reviewer', 'chat', 'vision', 'research']
  if (arch === 'arm64' || ramGB <= 10) return ['chat', 'library', 'tester', 'voice']
  return ['chat', 'coder', 'library', 'tester']
}

export function nodeRoles(cfg, hw = {}) {
  const set = (cfg?.roles || []).filter(r => ROLES.includes(r))
  return set.length ? set : defaultRoles(hw)
}

// Best online peer for a role: it lists the role, is not busy, then lowest load.
export function pickPeerForRole(role, peers) {
  const c = (peers || []).filter(p => p && p.online !== false && (p.roles || []).includes(role))
  c.sort((a, b) => (a.busy ? 1 : 0) - (b.busy ? 1 : 0) || (a.load ?? 9) - (b.load ?? 9))
  return c[0] || null
}

// 2.7.0: real dispatch. runOn "role" (or "role:<name>") becomes the name of the best peer that takes that role
// and allows remote jobs; otherwise the job stays local.
export function resolveRoleTarget(runOn, task, peers) {
  const m = String(runOn || '').match(/^role(?::(\w+))?$/); if (!m) return { runOn, role: null, peer: null }
  const role = m[1] || roleForTask(task); const p = pickPeerForRole(role, (peers || []).filter(x => x.remoteJobs !== false))
  return { runOn: p ? p.name : 'local', role, peer: p?.name || null }
}

// Design for the future Jetson cluster (no hardware yet).
export function jetsonPlan(n = 4) {
  const roles = [['coder', 'tester'], ['reviewer', 'research'], ['library', 'chat'], ['vision', 'voice']]
  return Array.from({ length: n }, (_, i) => ({ node: 'jetson-' + (i + 1), arch: 'aarch64', memGB: 8, model: i === 3 ? 'small vision model (<=4B)' : 'small model (3-4B, Q4)', roles: roles[i % roles.length] }))
}
