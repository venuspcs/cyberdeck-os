// Wrap the agent so it cannot see the session bus, AIME's config, or the network.
// The host Unix socket used by flatpak-spawn lives under the runtime dir.
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'

export const SANDBOX_REFUSAL = 'AIME will not run the agent: the sandbox (bwrap) is not available.'

// Release builds always sandbox. AIME_SANDBOX=0 is ignored.
// AIME_BWRAP=refuse is fail-closed (tests use it to prove a missing bwrap).
export function resolveBwrap() {
  if (process.env.AIME_BWRAP === 'refuse') return ''
  const candidates = ['/app/bin/bwrap', '/usr/bin/bwrap', '/bin/bwrap']
  for (const p of candidates) {
    try { if (fs.statSync(p).isFile()) return p } catch { /* next */ }
  }
  return ''
}

export function sandboxArgv(cmd, args, { runtimeDir, hide = [], projectDir, bwrap } = {}) {
  const bin = bwrap || resolveBwrap()
  const argv = [
    bin, '--unshare-net', '--unshare-pid', '--new-session', '--die-with-parent',
    '--ro-bind', '/', '/', '--dev', '/dev', '--proc', '/proc', '--tmpfs', '/tmp',
  ]
  const uid = process.getuid?.()
  const runUser = uid != null ? `/run/user/${uid}` : ''
  for (const dir of [runtimeDir, runUser, ...hide]) {
    if (dir && fs.existsSync(dir)) argv.push('--tmpfs', dir)
  }
  if (projectDir) argv.push('--bind', projectDir, projectDir)
  argv.push('--', cmd, ...args)
  return argv
}

export function hiddenDirs() {
  const home = os.homedir()
  const xdg = process.env.XDG_CONFIG_HOME || path.join(home, '.config')
  const data = process.env.XDG_DATA_HOME || path.join(home, '.local', 'share')
  return [
    path.join(xdg, 'aime'),
    path.join(data, 'aime'),
    path.join(home, '.ssh'),
    path.join(home, '.var', 'app', 'io.github.venuspcs.AIME'),
  ].filter(dir => { try { return fs.existsSync(dir) } catch { return false } })
}
