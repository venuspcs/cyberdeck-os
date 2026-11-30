// Identity of this install. The Flatpak build writes the short commit to /app/lib/aime/BUILD.
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const FILE = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'BUILD')

export function buildId() {
  const fromEnv = (process.env.AIME_BUILD || '').trim()
  if (fromEnv) return fromEnv
  try { return fs.readFileSync(FILE, 'utf8').trim() } catch { return '' }
}
