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

// 2.0.1: small models call bash without the required "description"; fill it from the command.
export function fillToolDescription(name, raw) {
  if (!/^(bash|shell|pwsh)$/.test(name || '')) return raw
  let obj = raw
  const encoded = typeof raw === 'string'
  if (encoded) { try { obj = JSON.parse(raw) } catch { return raw } }
  if (!obj || typeof obj !== 'object' || Array.isArray(obj) || typeof obj.command !== 'string') return raw
  if (typeof obj.description === 'string' && obj.description.trim()) return raw
  const next = { ...obj, description: ('Run: ' + obj.command.replace(/\s+/g, ' ').trim()).slice(0, 80) }
  return encoded ? JSON.stringify(next) : next
}

// 2.0.2: a write outside the project folder, or with a {placeholder} in its path, goes to the project folder instead.
const PH = /\{[A-Za-z_][\w-]*\}/
const WRITE_TOOLS = /^(write|edit|multiedit|str_replace_editor|create_file|apply_patch)$/i
export function fixWritePath(name, raw, projectDir) {
  if (!projectDir || !WRITE_TOOLS.test(name || '')) return raw
  let obj = raw
  const encoded = typeof raw === 'string'
  if (encoded) { try { obj = JSON.parse(raw) } catch { return raw } }
  if (!obj || typeof obj !== 'object' || Array.isArray(obj)) return raw
  const key = typeof obj.file_path === 'string' ? 'file_path' : typeof obj.path === 'string' ? 'path' : ''
  if (!key) return raw
  const p = obj[key]
  const root = String(projectDir).replace(/\/+$/, '')
  const abs = p.startsWith('/') || p.startsWith('~')
  const inside = abs ? (p === root || p.startsWith(root + '/')) : !p.split('/').includes('..')
  if (inside && !PH.test(p)) return raw
  const segs = p.split('/').filter(Boolean)
  const lastPh = segs.map(s => PH.test(s)).lastIndexOf(true)
  const rest = (lastPh >= 0 ? segs.slice(lastPh + 1) : (abs && p.startsWith(root + '/') ? segs.slice(root.split('/').filter(Boolean).length) : segs.slice(-1))).filter(s => s !== '..' && s !== '~' && !PH.test(s))
  if (!rest.length) return raw
  const next = { ...obj, [key]: rest.join('/') }
  return encoded ? JSON.stringify(next) : next
}
const DENIED = /permission denied|not permitted|read-only file system|EACCES|EROFS|outside the (?:project|workspace)|no such file or directory[^\n]*\{/i
export function hintDeniedWrites(messages, projectDir) {
  if (!projectDir || !Array.isArray(messages)) return messages
  return messages.map(m => (m?.role === 'tool' && typeof m.content === 'string' && DENIED.test(m.content) && !m.content.includes('AIME: save files'))
    ? { ...m, content: m.content + `\nAIME: save files inside the project folder ${projectDir} using relative paths like app.py. Do not use paths outside it or {placeholder} names.` }
    : m)
}
// 2.0.2: lines a chat-only model must not write (it has no tools)
const FAKE_LINE = /^\s*(?:[-*•>]\s*)?(?:[✅✔▶️🔧📝💾🔄⬆️🧭]+\s*)?(?:\*\*)?(?:running:|ran\b|executing\b|executed\b|wrote\b|saved\b|created\b|updated\b|modified\b|revised\b|edited\b|files? (?:created|changed|revised|updated|modified|written)|task complete|job (?:id|[0-9a-f]{8})|exit code|tool (?:call|result))/iu
export function scrubFakeClaims(text) {
  const lines = String(text || '').split('\n')
  const kept = lines.filter(l => !FAKE_LINE.test(l))
  if (kept.length === lines.length) return { text: String(text || ''), removed: 0 }
  return { text: kept.join('\n').trim() + '\n\n_AIME removed lines that claimed tool runs or file changes. Chat mode cannot run tools or change files; send it as a job to change code._', removed: lines.length - kept.length }
}

export function normalizeMessagePermissions(message, projectDir) {
  if (!message?.tool_calls?.length) return message
  return {
    ...message,
    tool_calls: message.tool_calls.map(tc => {
      if (!tc?.function) return tc
      return { ...tc, function: { ...tc.function, arguments: fixWritePath(tc.function.name, fillToolDescription(tc.function.name, normalizeToolArguments(tc.function.arguments)), projectDir) } }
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
  try { r = await sendUpstream(ep.baseURL + '/chat/completions', ep.headers, { ...body, messages: hintDeniedWrites(body.messages, opts.projectDir), model: upstreamModel, stream: false, stream_options: undefined }, opts.signal) }
  catch (e) {
    if (res.headersSent || res.writableEnded) return
    res.writeHead(502, { 'content-type': 'application/json' }); return res.end(JSON.stringify({ error: { message: `model endpoint unreachable: ${e.message}` } }))
  }
  if (!r.ok) { opts.onError?.(`HTTP ${r.status}`); res.writeHead(r.status, { 'content-type': 'application/json' }); return res.end(await r.text()) }
  const j = await r.json(); const ch = j.choices?.[0]; if (!ch) { res.writeHead(502); return res.end(JSON.stringify(j)) }
  const msg = normalizeMessagePermissions(repairToolCalls(ch.message, body.tools), opts.projectDir); const repaired = msg !== ch.message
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
