// Model router: resolves {provider, model} to an OpenAI-compatible endpoint (local Ollama, any custom
// endpoint, or a LAN peer's AIME), lists models, and proxies chat completions (streaming passthrough).
import { post } from './http.mjs'
import { peerFetch } from './peerlink.mjs'
import { beginGeneration, endGeneration } from './models.mjs'

// "auto" and "aime" mean the local router. They are not provider ids.
export function resolveProvider(provider, providers = {}) {
  const name = String(provider || '')
  if (providers[name]) return name
  if (!name || name === 'auto' || name === 'aime' || name === 'aime-agent') return providers.ollama ? 'ollama' : name
  return name
}
export function isAgentModel(id) {
  const text = String(id || '').trim()
  return text === 'aime' || text === 'auto' || text.startsWith('aime-agent/')
}

export class Router {
  constructor(global, peers) { this.global = global; this.peers = peers }

  async localModels(providers = this.global.providers) {
    const out = []
    for (const [id, p] of Object.entries(providers)) {
      try {
        if (p.kind === 'ollama') {
          const base = p.baseURL.replace(/\/v1\/?$/, '')
          const r = await fetch(base + '/api/tags', { signal: AbortSignal.timeout(3000) })
          for (const m of (await r.json()).models || []) out.push({ provider: id, model: m.name, size: m.size, params: m.details?.parameter_size, tools: (m.capabilities || []).includes('tools'), capabilities: m.capabilities, visionOnly: /moondream|\bllava\b|bakllava|minicpm-v/i.test(m.name) || ((m.capabilities || []).includes('vision') && !(m.capabilities || []).includes('completion')) })
        } else {
          const r = await fetch(p.baseURL.replace(/\/$/, '') + '/models', { headers: auth(p), signal: AbortSignal.timeout(3000) })
          for (const m of (await r.json()).data || []) out.push({ provider: id, model: m.id })
        }
      } catch { /* provider offline */ }
    }
    return out
  }

  // Everything this node can reach: own models + every peer's advertised models.
  async allModels() {
    const mine = await this.localModels()
    const peer = this.peers.list().flatMap(p => (p.models || []).map(m => ({ provider: `peer:${p.name}`, model: m.model, peer: p.name })))
    return [...mine, ...peer]
  }

  endpoint(provider, providers = this.global.providers) {
    const resolved = resolveProvider(provider, providers)
    if (resolved.startsWith('peer:')) {
      const p = this.peers.get(resolved.slice(5)); if (!p) throw new Error(`peer ${resolved} not online`)
      return { baseURL: p.url + '/v1', headers: {}, viaPeer: true }
    }
    const p = providers[resolved]; if (!p) throw new Error(`unknown provider ${provider}`)
    return { baseURL: p.baseURL.replace(/\/$/, ''), headers: auth(p) }
  }

  // Model ids exposed on /v1 look like "ollama/qwen3-coder:30b" or "peer:desktop-pc/qwen3-coder:30b".
  // "aime" and "auto" are the router, not a provider named auto.
  parse(id) {
    const text = String(id || '').trim()
    if (!text || text === 'aime' || text === 'auto' || text === 'auto/auto' || text === 'auto/aime' || text === 'aime/auto') {
      return { provider: 'ollama', model: 'auto' }
    }
    const i = text.indexOf('/'); if (i < 0) return { provider: 'ollama', model: text }
    return { provider: resolveProvider(text.slice(0, i), this.global.providers), model: text.slice(i + 1) }
  }

  // Peer model calls use the pairing-key client. Local calls use plain HTTP.
  transportFor(ep) {
    if (!ep?.viaPeer) return null
    return (url, _headers, body, signal) => peerFetch(this.global, url, { method: 'POST', body, timeout: 0, signal })
  }

  async proxyChat(body, res, opts = {}) {
    const { provider, model } = this.parse(body.model)
    const ep = this.endpoint(provider)
    if (!ep.viaPeer && opts.admit) {
      const gate = await opts.admit(model)
      if (!gate.ok) {
        res.writeHead(gate.status || 409, { 'content-type': 'application/json' })
        return res.end(JSON.stringify({ error: { message: gate.error || 'model does not fit' } }))
      }
    }
    // a peer exposes its local models as "<provider>/<model>"; ask it for its own default provider. Ollama stays on that machine.
    const upstreamModel = ep.viaPeer ? `${this.peers.get(provider.slice(5)).defaultProvider || 'ollama'}/${model}` : model
    const payload = { ...body, model: upstreamModel }
    if (opts.scrub) payload.stream = false
    if (opts.keepAlive && !ep.viaPeer) payload.keep_alive = opts.keepAlive
    if (opts.think === false && !ep.viaPeer) payload.think = false
    const track = !ep.viaPeer
    if (track) beginGeneration(model)
    let r
    try {
      const transport = this.transportFor(ep)
      r = transport ? await transport(ep.baseURL + '/chat/completions', ep.headers, payload, opts.signal) : await post(ep.baseURL + '/chat/completions', ep.headers, payload, opts.signal)
      const type = r.headers['content-type'] || 'application/json'
      if (opts.scrub && r.ok) {                          // 2.0.2: chat mode, drop made-up tool/status lines
        const j = await r.json(); const c = j.choices?.[0]
        const clean = opts.scrub(c?.message?.content || '').text
        const content = (opts.prefix ? opts.prefix + '\n\n' : '') + clean
        if (body.stream) {
          res.writeHead(200, { 'content-type': 'text/event-stream; charset=utf-8', 'cache-control': 'no-cache, no-transform', 'x-accel-buffering': 'no' })
          res.write(`data: ${JSON.stringify({ object: 'chat.completion.chunk', model: body.model, choices: [{ index: 0, delta: { role: 'assistant', content }, finish_reason: null }] })}\n\n`)
          res.end(`data: ${JSON.stringify({ object: 'chat.completion.chunk', model: body.model, choices: [{ index: 0, delta: {}, finish_reason: 'stop' }] })}\n\ndata: [DONE]\n\n`)
        } else {
          if (c?.message) c.message.content = content
          res.writeHead(200, { 'content-type': 'application/json' }); res.end(JSON.stringify(j))
        }
        return
      }
      if (opts.prefix && r.ok && body.stream) {          // announce the router's choice as the first streamed chunk
        res.writeHead(200, { 'content-type': type, 'cache-control': 'no-cache, no-transform', 'x-accel-buffering': 'no' }); res.flushHeaders?.()
        res.write(`data: ${JSON.stringify({ object: 'chat.completion.chunk', model: body.model, choices: [{ index: 0, delta: { role: 'assistant', content: opts.prefix + '\n\n' }, finish_reason: null }] })}\n\n`)
      } else if (opts.prefix && r.ok) {
        const j = await r.json(); const c = j.choices?.[0]; if (c?.message) c.message.content = opts.prefix + '\n\n' + (c.message.content || '')
        res.writeHead(200, { 'content-type': 'application/json' }); res.end(JSON.stringify(j)); return
      } else res.writeHead(r.status, { 'content-type': type })
      try { for await (const chunk of r.stream) res.write(chunk) } finally { res.end() }
    } finally {
      if (track) endGeneration(model)
    }
  }
}
const auth = p => (p.apiKey || (p.apiKeyEnv && process.env[p.apiKeyEnv])) ? { authorization: `Bearer ${p.apiKey || process.env[p.apiKeyEnv]}` } : {}
