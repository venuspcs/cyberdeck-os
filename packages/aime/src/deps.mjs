// Dependency detection + consent-gated first-run installer.
// Inside Flatpak, host programs are reached with `flatpak-spawn --host` (needs --talk-name=org.freedesktop.Flatpak).
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { execFile } from 'node:child_process'; import { promisify } from 'node:util'
const run = promisify(execFile)
export const IN_FLATPAK = fs.existsSync('/.flatpak-info')
export const IS_WINDOWS = process.platform === 'win32'
const BUNDLED = process.env.AIME_BUNDLED_NODE_MODULES || '/app/lib/aime/node_modules'

const PRIV = /^(sudo|pkexec|su|doas|sudoedit)$/
const baseName = s => String(s).split('/').pop()
// System directories stay first on PATH. dsh and rea are still the copies installed for this user.
function userTool(cmd) {
  if (String(cmd).includes('/') || (cmd !== 'dsh' && cmd !== 'rea')) return cmd
  const installed = path.join(os.homedir(), '.local', 'bin', cmd)
  return fs.existsSync(installed) ? installed : cmd
}
export function inFlatpak() {
  return fs.existsSync('/.flatpak-info') || process.env.AIME_FLATPAK === '1'
}
export function hostCmd(cmd, args = []) {
  // The agent never gets a host sudo/pkexec, including via flatpak-spawn --host.
  if (PRIV.test(baseName(cmd)) || args.some(a => PRIV.test(baseName(a)))) throw new Error('host privilege tools are not available to the agent')
  // Prefer the copies of dsh/rea bundled in the Flatpak; only fall back to the host's.
  if (inFlatpak()) {
    const bundledPath = { dsh: path.join(BUNDLED, '.bin', 'dsh'), rea: path.join(BUNDLED, '.bin', 'rea') }[cmd]
    if (bundledPath) {
      if (fs.existsSync(bundledPath)) return [bundledPath, args]
      throw new Error(`${cmd} is not bundled in this Flatpak (looked for ${bundledPath}). A job cannot use a host copy. Reinstall AIME.`)
    }
    // A program that exists inside the sandbox stays there. Host tools do not.
    if (path.isAbsolute(cmd) && fs.existsSync(cmd)) return [cmd, args]
    // `--` stops flatpak-spawn from treating the tool's own flags as its flags.
    // Clearing the library path stops the sandbox runtime from hiding the host's GPU libraries.
    return ['flatpak-spawn', ['--host', '--env=LD_LIBRARY_PATH=', '--env=LD_PRELOAD=', '--', cmd, ...args]]
  }
  return [userTool(cmd), args]
}

async function has(cmd, args = ['--version']) {
  try { const [c, a] = hostCmd(cmd, args); const { stdout } = await run(c, a, { timeout: 8000, shell: IS_WINDOWS }); return stdout.trim().split('\n')[0] } catch { return null }
}
async function ollamaApi(url) { try { const r = await fetch(url.replace(/\/v1\/?$/, '') + '/api/version', { signal: AbortSignal.timeout(2000) }); return (await r.json()).version } catch { return null } }

export async function check(cfg) {
  return {
    platform: IS_WINDOWS ? 'windows' : IN_FLATPAK ? 'flatpak' : 'linux',
    node: process.version,
    ollama: { api: await ollamaApi(cfg.providers.ollama.baseURL), cli: await has('ollama') },
    dsh: await has('dsh'),
    rea: await has('rea'),
    docker: await has('docker')
  }
}

// Exact commands AIME would run, per dependency. Nothing runs without {consent:true} from the GUI.
export function plan(status) {
  const steps = []
  if (!status.ollama.api) steps.push(IS_WINDOWS
    ? { dep: 'ollama', cmd: 'winget install --id Ollama.Ollama -e --accept-package-agreements' }
    : { dep: 'ollama', root: true, cmd: 'install-ollama', note: 'The allowlisted helper installs the distro package when one exists. It does not download a root script.' })
  if (!status.dsh) steps.push({ dep: 'dsh', cmd: inFlatpak() ? 'missing from this Flatpak; reinstall AIME' : 'npm install -g --prefix ~/.local @deepseek-ai/dsh@0.2.2-rc.5' })
  if (!status.rea) steps.push({ dep: 'rea', cmd: inFlatpak() ? 'missing from this Flatpak; reinstall AIME' : 'npm install -g --prefix ~/.local rea-agents@6.10.1' })
  return steps
}

// POLICY: the daemon never runs anything as root. Steps with root:true (or any sudo/pkexec/su/doas) are refused here; the desktop app
// shows the exact command and runs it itself through an interactive pkexec prompt after the user approves.
export const ROOT_RE = /(^|[\s;&|(`])(sudo|pkexec|su|doas|sudoedit)(\s|$)/
export async function install(step, consent) {
  if (!consent) throw new Error('consent required')
  if (step.root || ROOT_RE.test(step.cmd || '') || /[;&|`$<>\n]/.test(step.cmd || '')) return { ok: false, needsRoot: true, cmd: step.cmd, note: 'This step needs root or a shell. AIME does not run it; approve the allowlisted helper in the app, or run it yourself.' }
  if (step.cmd.startsWith('(')) return { ok: true, skipped: true }
  const [c, a] = IS_WINDOWS ? ['powershell', ['-NoProfile', '-Command', step.cmd]] : hostCmd('sh', ['-c', step.cmd])
  const { stdout, stderr } = await run(c, a, { timeout: 15 * 60_000 })
  return { ok: true, stdout, stderr }
}
