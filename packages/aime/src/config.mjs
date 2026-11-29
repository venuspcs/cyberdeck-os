// AIME configuration: global (~/.config/aime/config.json) + per-project (.aime/project.json)
import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os'

export const CONFIG_DIR = process.env.AIME_CONFIG_DIR || path.join(process.env.XDG_CONFIG_HOME || path.join(os.homedir(), '.config'), 'aime')
export const DATA_DIR = process.env.AIME_DATA_DIR || path.join(process.env.XDG_DATA_HOME || path.join(os.homedir(), '.local', 'share'), 'aime')

export const DEFAULTS = {
  nodeName: os.hostname(),
  listen: { host: '0.0.0.0', port: 8765 },
  apiKey: '',                        // if set, required as Bearer token on /v1 and /api (LAN + Open WebUI)
  providers: {                       // any OpenAI-compatible endpoint; "ollama" kind also reads /api/tags
    ollama: { kind: 'ollama', baseURL: 'http://127.0.0.1:11434/v1' }
  },
  defaultModel: { provider: 'auto', model: 'auto' },   // 'auto' = AIME's model router; a project's own "model" always wins
  router: { marginGB: 3, kvGB: 1.5, maxParamsB: null, localBonus: 1.0, exclude: [] }, // exclude: persistent model-name substrings the router never uses
  plan: { delaySec: 10, askOnSuggestions: true, consentTimeoutMin: 30 }, // model plan shown before every job; pause lets the user STOP
  catalog: { enabled: true, ttlHours: 24, maxSuggestions: 3, betterFactor: 1.25, newDays: 90 }, // better/newer model check (Ollama library, cached)
  peers: {
    discovery: true,                 // UDP multicast beacon on the LAN
    multicast: '239.255.73.77', port: 8766,
    static: []                       // e.g. ["http://desktop-pc.local:8765"] for peers on another subnet / VPN
  },
  dsh: { bin: 'dsh', profile: 'headless', permissionMode: 'workspace-write' },
  projectsRoot: path.join(os.homedir(), 'AIME-Projects')
}

function deepMerge(a, b) {
  if (Array.isArray(b) || typeof b !== 'object' || b === null) return b ?? a
  const out = { ...a }
  for (const [k, v] of Object.entries(b)) out[k] = (a && typeof a[k] === 'object' && !Array.isArray(a[k])) ? deepMerge(a[k], v) : v
  return out
}
const readJson = f => { try { return JSON.parse(fs.readFileSync(f, 'utf8')) } catch { return null } }

export function loadGlobal() {
  const cfg = deepMerge(DEFAULTS, readJson(path.join(CONFIG_DIR, 'config.json')) || {})
  if (process.env.AIME_PORT) cfg.listen.port = +process.env.AIME_PORT
  if (process.env.AIME_NODE_NAME) cfg.nodeName = process.env.AIME_NODE_NAME
  if (process.env.AIME_OLLAMA_URL) cfg.providers.ollama.baseURL = process.env.AIME_OLLAMA_URL
  if (process.env.AIME_STATIC_PEERS) cfg.peers.static = process.env.AIME_STATIC_PEERS.split(',').filter(Boolean)
  if (process.env.AIME_DISCOVERY === '0') cfg.peers.discovery = false
  return cfg
}

// Per-project file: <project>/.aime/project.json
// { "name": "...", "model": {"provider":"ollama","model":"qwen3-coder:30b"},
//   "fallbacks": [{"provider":"peer:desktop-pc","model":"qwen3-coder:30b"}],
//   "providers": { "lmstudio": {"kind":"openai","baseURL":"http://127.0.0.1:1234/v1"} },
//   "runOn": "auto" | "local" | "<peer name>", "skills": ["rea"] }
export function loadProject(dir, global) {
  const p = readJson(path.join(dir, '.aime', 'project.json')) || {}
  return {
    dir, name: p.name || path.basename(dir),
    model: p.model || global.defaultModel, auto: (p.model || global.defaultModel).provider === 'auto',
    fallbacks: p.fallbacks || [], exclude: p.exclude || [],
    providers: { ...global.providers, ...(p.providers || {}) },
    runOn: p.runOn || 'auto',
    skills: p.skills || []
  }
}

export function initProject(dir, model) {
  fs.mkdirSync(path.join(dir, '.aime'), { recursive: true })
  const f = path.join(dir, '.aime', 'project.json')
  if (!fs.existsSync(f)) fs.writeFileSync(f, JSON.stringify({ name: path.basename(dir), ...(model && model.provider !== 'auto' ? { model } : {}), runOn: 'auto', fallbacks: [] }, null, 2))
  return f
}
