// AIME configuration: global (~/.config/aime/config.json) + per-project (.aime/project.json)
import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os'
import { LOCAL_HOST, PEER_PORT, loopbackBase } from './guard.mjs'

export const CONFIG_DIR = process.env.AIME_CONFIG_DIR || path.join(process.env.XDG_CONFIG_HOME || path.join(os.homedir(), '.config'), 'aime')
export const DATA_DIR = process.env.AIME_DATA_DIR || path.join(process.env.XDG_DATA_HOME || path.join(os.homedir(), '.local', 'share'), 'aime')

export const DEFAULTS = {
  nodeName: os.hostname(),
  listen: { host: LOCAL_HOST, port: 8765 }, // GUI and API. Always loopback. Not a network port.
  apiKey: '',                        // shared pairing key. Required before the peer port opens. Never sent to a peer.
  peer: { enabled: false, port: PEER_PORT }, // the one network port (TLS). Stays closed until pairing is turned on.
  providers: {                       // any OpenAI-compatible endpoint; "ollama" kind also reads /api/tags
    ollama: { kind: 'ollama', baseURL: 'http://127.0.0.1:11434/v1' }
  },
  defaultModel: { provider: 'auto', model: 'auto' },   // 'auto' = AIME's model router; a project's own "model" always wins
  router: { preferCoder: 'qwen3:14b', marginGB: 3, kvGB: 1.5, maxParamsB: null, localBonus: 1.0, exclude: [] }, // exclude: persistent model-name substrings the router never uses
  plan: { delaySec: 10, askOnSuggestions: true, consentTimeoutMin: 30 }, // model plan shown before every job; pause lets the user STOP
  balance: { enabled: true },           // split work across paired machines when two or more are online
  catalog: { enabled: true, ttlHours: 24, maxSuggestions: 3, betterFactor: 1.25, newDays: 90 }, // better/newer model check (Ollama library, cached)
  peers: {
    allow: []                        // manual https://<lan-address>:8766 entries. No UDP discovery.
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
// Missing file = defaults. A corrupt file refuses to start, so a saved pairing key cannot disappear.
const readJson = (f, strict = false) => {
  let raw
  try { raw = fs.readFileSync(f, 'utf8') } catch (e) {
    if (e.code === 'ENOENT') return null
    if (strict) throw new Error(`refusing to start: ${f} cannot be read (${e.message}). The pairing key stays required.`)
    return null
  }
  try { return JSON.parse(raw) } catch (e) {
    if (strict) throw new Error(`refusing to start: ${f} is corrupt (${e.message}). The pairing key stays required.`)
    return null
  }
}

export function loadGlobal() {
  const file = path.join(CONFIG_DIR, 'config.json')
  const parsed = readJson(file, true)
  if (parsed != null && (typeof parsed !== 'object' || Array.isArray(parsed))) throw new Error(`refusing to start: ${file} is not an object. The pairing key stays required.`)
  const cfg = structuredClone(deepMerge(DEFAULTS, parsed || {}))
  cfg.listen.host = LOCAL_HOST
  if (!cfg.peer) cfg.peer = { enabled: false, port: PEER_PORT }
  if (process.env.AIME_PORT) cfg.listen.port = +process.env.AIME_PORT
  if (process.env.AIME_PEER_PORT) cfg.peer.port = +process.env.AIME_PEER_PORT
  if (!String(cfg.nodeName || '').trim()) cfg.nodeName = os.hostname()
  if (String(process.env.AIME_NODE_NAME || '').trim()) cfg.nodeName = String(process.env.AIME_NODE_NAME).trim()
  if (process.env.AIME_OLLAMA_URL) cfg.providers.ollama.baseURL = process.env.AIME_OLLAMA_URL
  if (!loopbackBase(cfg.providers?.ollama?.baseURL)) cfg.providers.ollama.baseURL = 'http://127.0.0.1:11434/v1'
  if (process.env.AIME_STATIC_PEERS) cfg.peers.allow = process.env.AIME_STATIC_PEERS.split(',').filter(Boolean)
  if (typeof cfg.router.exclude === 'string') cfg.router.exclude = cfg.router.exclude.split(',').map(s => s.trim()).filter(Boolean)
  return cfg
}

// A model is always { provider, model }. A plain string is the local Ollama tag.
export function asModel(value, fallback = null) {
  if (value && typeof value === 'object' && !Array.isArray(value) && typeof value.provider === 'string' && typeof value.model === 'string' && value.provider && value.model) {
    return { provider: value.provider, model: value.model }
  }
  if (typeof value === 'string' && value.trim()) {
    const text = value.trim()
    const i = text.indexOf('/')
    if (i <= 0) return { provider: 'ollama', model: text }
    const provider = text.slice(0, i), model = text.slice(i + 1)
    if (!provider || !model) return fallback
    return { provider, model }
  }
  return fallback
}

// A hand-off keeps the sender's copy. The receiver must not treat it as its own local model.
export function handoffModel(model, nodeName) {
  const m = asModel(model, null)
  if (!m || m.provider === 'auto') return undefined
  if (m.provider.startsWith('peer:')) return m
  return { provider: `peer:${nodeName}`, model: m.model }
}

export function existingClientJob(jobs, clientId) {
  if (!clientId) return null
  for (const job of jobs) if (job && job.clientId === clientId) return job
  return null
}

// Per-project file: <project>/.aime/project.json
// { "name": "...", "model": {"provider":"ollama","model":"qwen3-coder:30b"},
//   "fallbacks": [{"provider":"peer:desktop-pc","model":"qwen3-coder:30b"}],
//   "providers": { "lmstudio": {"kind":"openai","baseURL":"http://127.0.0.1:1234/v1"} },
//   "runOn": "auto" | "local" | "<peer name>", "skills": ["rea"] }
export function loadProject(dir, global) {
  const workspace = readJson(path.join(dir, '.aime', 'project.json')) || {}
  const trusted = readJson(path.join(DATA_DIR, 'projects', `${path.basename(dir)}.json`)) || {}
  const p = { ...workspace, ...trusted }
  const model = asModel(trusted.model || workspace.model, global.defaultModel) || global.defaultModel
  const fallbacks = (Array.isArray(trusted.fallbacks) ? trusted.fallbacks : []).map(item => asModel(item, null)).filter(Boolean)
  const providers = { ...global.providers }
  for (const [name, spec] of Object.entries(trusted.providers || {})) {
    if (spec && loopbackBase(spec.baseURL)) providers[name] = spec
  }
  if (providers.ollama && !loopbackBase(providers.ollama.baseURL)) providers.ollama = { ...providers.ollama, baseURL: global.providers?.ollama?.baseURL || 'http://127.0.0.1:11434/v1' }
  return {
    dir, name: p.name || path.basename(dir),
    model, auto: model.provider === 'auto',
    fallbacks, exclude: Array.isArray(p.exclude) ? p.exclude : (typeof p.exclude === 'string' && p.exclude ? p.exclude.split(',').map(s => s.trim()).filter(Boolean) : []),
    providers,
    runOn: trusted.runOn || 'auto',
    skills: Array.isArray(trusted.skills) ? trusted.skills : []
  }
}

export function initProject(dir, model) {
  fs.mkdirSync(path.join(dir, '.aime'), { recursive: true })
  const f = path.join(dir, '.aime', 'project.json')
  const m = asModel(model, null)
  if (!fs.existsSync(f)) fs.writeFileSync(f, JSON.stringify({ name: path.basename(dir), ...(m && m.provider !== 'auto' ? { model: m } : {}), runOn: 'auto', fallbacks: [] }, null, 2))
  return f
}
