// Tool-call repair for weak local models. Many small models (qwen2.5-coder:7b, llama3.2:3b...) emit a tool call as
// plain JSON text -- {"name":"edit","arguments":{...}} -- which Ollama doesn't convert to tool_calls, so the agent
// just "answers" with JSON and stops. AIME sits between dsh and the model: for requests that carry tools it asks the
// upstream non-streaming, repairs text tool calls into real tool_calls, and re-streams the result to dsh.
import { randomUUID } from 'node:crypto'
import { post } from './http.mjs'

export function extractJsonValues(text) {
  const out = []
  const s = String(text || '')
  for (let i = 0; i < s.length; i++) {
    if (s[i] !== '{') continue
    let depth = 0, inStr = false, esc = false
    for (let j = i; j < s.length; j++) {
      const c = s[j]
      if (inStr) { if (esc) esc = false; else if (c === '\\') esc = true; else if (c === '"') inStr = false; continue }
      if (c === '"') inStr = true
      else if (c === '{') depth++
      else if (c === '}') {
        depth--
        if (depth === 0) {
          try { out.push(JSON.parse(s.slice(i, j + 1))) } catch { /* not a tool call */ }
          i = j
          break
        }
      }
    }
  }
  return out
}

function candidates(text) {
  const out = []; const t = text.trim()
  const fenced = [...t.matchAll(/```(?:json)?\s*([\s\S]*?)```/g)].map(m => m[1])
  const tagged = [...t.matchAll(/<tool_call>\s*([\s\S]*?)\s*<\/tool_call>/g)].map(m => m[1])
  for (const c of [...tagged, ...fenced, t]) {
    try { const j = JSON.parse(c.trim()); out.push(...(Array.isArray(j) ? j : [j])); if (out.length) break } catch { /* try next */ }
  }
  if (!out.length) out.push(...extractJsonValues(t))
  return out
}

const DANGEROUS = new Set(['bash', 'write', 'shell', 'exec'])

// Unknown permission values are dropped so the job's own mode is used.
// read-only is the only value kept, because it cannot widen the job.
export function normalizeToolArguments(raw) {
  let obj = raw
  const encoded = typeof raw === 'string'
  if (encoded) {
    try { obj = JSON.parse(raw) } catch { return raw }
  }
  if (!obj || typeof obj !== 'object' || Array.isArray(obj)) return raw
  if (!('sandbox_permissions' in obj) && !('justification' in obj)) return raw
  const next = { ...obj }
  if (next.sandbox_permissions !== 'read-only') delete next.sandbox_permissions
  // dsh rejects justification unless a sandbox_permissions value is kept with it.
  if ('justification' in next && next.sandbox_permissions !== 'read-only') delete next.justification
  return encoded ? JSON.stringify(next) : next
}

export function normalizeMessagePermissions(message) {
  if (!message?.tool_calls?.length) return message
  return {
    ...message,
    tool_calls: message.tool_calls.map(tc => {
      if (!tc?.function) return tc
      return { ...tc, function: { ...tc.function, arguments: normalizeToolArguments(tc.function.arguments) } }
    }),
  }
}
export function repairToolCalls(message, tools) {
  if (!tools?.length || message.tool_calls?.length || typeof message.content !== 'string' || !message.content.trim()) return message
  const text = message.content.trim()
  if (text.includes('```') || !text.startsWith('{') || !text.endsWith('}')) return message
  let parsed
  try { parsed = JSON.parse(text) } catch { return message }
  const name = parsed.name ?? parsed.function?.name ?? parsed.tool
  const args = parsed.arguments ?? parsed.parameters ?? parsed.function?.arguments ?? parsed.args ?? {}
  if (!name || DANGEROUS.has(name)) return message
  const names = new Set(tools.map(t => t.function?.name))
  if (!names.has(name)) return message
  return { ...message, content: '', tool_calls: [{ id: 'call_' + randomUUID().slice(0, 8), type: 'function', function: { name, arguments: typeof args === 'string' ? args : JSON.stringify(args) } }] }
}

export async function proxyWithRepair(ep, upstreamModel, body, res, opts = {}) {
  const wantStream = !!body.stream
  const sendUpstream = opts.transport || post
  let r
  try { r = await sendUpstream(ep.baseURL + '/chat/completions', ep.headers, { ...body, model: upstreamModel, stream: false, stream_options: undefined }, opts.signal) }
  catch (e) {
    if (res.headersSent || res.writableEnded) return
    res.writeHead(502, { 'content-type': 'application/json' }); return res.end(JSON.stringify({ error: { message: `model endpoint unreachable: ${e.message}` } }))
  }
  if (!r.ok) { res.writeHead(r.status, { 'content-type': 'application/json' }); return res.end(await r.text()) }
  const j = await r.json(); const ch = j.choices?.[0]; if (!ch) { res.writeHead(502); return res.end(JSON.stringify(j)) }
  const msg = normalizeMessagePermissions(repairToolCalls(ch.message, body.tools)); const repaired = msg !== ch.message
  const finish = msg.tool_calls?.length ? 'tool_calls' : (ch.finish_reason || 'stop')
  if (!wantStream) { res.writeHead(200, { 'content-type': 'application/json' }); return res.end(JSON.stringify({ ...j, choices: [{ ...ch, message: msg, finish_reason: finish }], aime_repaired: repaired })) }
  res.writeHead(200, { 'content-type': 'text/event-stream', 'cache-control': 'no-cache' })
  const base = { id: j.id || 'aime-' + randomUUID().slice(0, 8), object: 'chat.completion.chunk', created: j.created || Math.floor(Date.now() / 1000), model: j.model }
  const send = (delta, fr = null, extra = {}) => res.write(`data: ${JSON.stringify({ ...base, choices: [{ index: 0, delta, finish_reason: fr }], ...extra })}\n\n`)
  send({ role: 'assistant', content: '' })
  if (msg.reasoning) send({ reasoning: msg.reasoning, reasoning_content: msg.reasoning })
  if (msg.content) send({ content: msg.content })
  ;(msg.tool_calls || []).forEach((tc, index) => send({ tool_calls: [{ index, id: tc.id, type: 'function', function: tc.function }] }))
  send({}, finish)
  if (j.usage) res.write(`data: ${JSON.stringify({ ...base, choices: [], usage: j.usage })}\n\n`)
  res.end('data: [DONE]\n\n')
}
