// Jobs live in the user data directory. 1.0.5 wrote them under ~/.local/share/aime/jobs
// even when XDG_DATA_HOME (and the Flatpak data dir) was somewhere else.
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'

export function legacyJobsDir(home = os.homedir()) {
  return path.join(home, '.local', 'share', 'aime', 'jobs')
}

export function jobsDir(dataDir, home = os.homedir()) {
  const dest = path.join(dataDir, 'jobs')
  fs.mkdirSync(dest, { recursive: true, mode: 0o700 })
  try { fs.chmodSync(dest, 0o700) } catch { /* already private */ }
  const legacy = legacyJobsDir(home)
  if (path.resolve(legacy) === path.resolve(dest) || !fs.existsSync(legacy)) return dest
  for (const name of fs.readdirSync(legacy)) {
    if (!name.endsWith('.json')) continue
    const src = path.join(legacy, name)
    const dst = path.join(dest, name)
    if (!fs.existsSync(dst) && fs.statSync(src).isFile()) {
      fs.copyFileSync(src, dst)
      try { fs.chmodSync(dst, 0o600) } catch { /* mode flag */ }
    }
  }
  return dest
}
