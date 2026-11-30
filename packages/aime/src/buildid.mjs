// Identity of this install. CI writes packages/aime/BUILD with the commit before the Flatpak build.
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const FILE = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'BUILD')

export function buildId() {
  const fromEnv = (process.env.AIME_BUILD || '').trim()
  if (fromEnv) return fromEnv
  try { return fs.readFileSync(FILE, 'utf8').trim() } catch { return '' }
}
