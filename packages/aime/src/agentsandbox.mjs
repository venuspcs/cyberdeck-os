// Wrap the agent so it cannot see the session bus, AIME's config, or the network.
// The host Unix socket used by flatpak-spawn lives under the runtime dir.
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'

export function sandboxAvailable() {
  // Off unless asked. Turning the network off also cuts the agent off from the local model.
  if (process.env.AIME_SANDBOX !== '1') return false
  return fs.existsSync('/usr/bin/bwrap') || fs.existsSync('/bin/bwrap')
}

export function sandboxArgv(cmd, args, { runtimeDir, hide = [], projectDir } = {}) {
  const bwrap = fs.existsSync('/usr/bin/bwrap') ? '/usr/bin/bwrap' : 'bwrap'
  const argv = [
    bwrap, '--unshare-net', '--unshare-pid', '--new-session', '--die-with-parent',
    '--ro-bind', '/', '/', '--dev', '/dev', '--proc', '/proc', '--tmpfs', '/tmp',
  ]
  if (runtimeDir) argv.push('--tmpfs', runtimeDir)
  for (const dir of hide) if (dir) argv.push('--tmpfs', dir)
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
