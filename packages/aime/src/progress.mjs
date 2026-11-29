// Turns raw dsh NDJSON events into short, human lines for the Open WebUI stream.
const short = (s, n = 90) => { s = String(s ?? '').replace(/\s+/g, ' ').trim(); return s.length > n ? s.slice(0, n - 1) + '…' : s }
const base = f => String(f || '').split('/').slice(-2).join('/')

// ctx = per-job scratch { calls: Map(callId -> {tool,input}) }
export function progressLine(ev, ctx) {
  ctx.calls ||= new Map()
  if (ev.type === 'route') return ev.text
  if (ev.type === 'tool_call') {
    ctx.calls.set(ev.callId, ev); const i = ev.input || {}
    switch (ev.tool) {
      case 'write': return `✏️ Writing \`${base(i.file_path || i.path)}\``
      case 'edit': case 'multiedit': case 'apply_patch': case 'patch': return `✏️ Editing \`${base(i.file_path || i.path)}\``
      case 'read': return `📖 Reading \`${base(i.file_path || i.path)}\``
      case 'bash': case 'pwsh': return `▶️ Running: \`${short(i.command, 80)}\`${i.description ? ` — ${short(i.description, 60)}` : ''}`
      case 'grep': case 'glob': case 'fs_search': return `🔍 Searching${i.pattern ? ` for \`${short(i.pattern, 40)}\`` : ''}`
      default: return `🔧 ${ev.tool}${i.description ? `: ${short(i.description, 60)}` : ''}`
    }
  }
  if (ev.type === 'tool_result') {
    const call = ctx.calls.get(ev.callId) || {}; const res = String(ev.result ?? '')
    if (ev.status === 'error') return `❌ ${call.tool || 'tool'} failed: ${short(res.replace(/^Error:\s*/i, ''), 100)}`
    if (call.tool === 'bash' || call.tool === 'pwsh') {
      const code = res.match(/\[exit code:\s*(-?\d+)\]/i)
      const ran = res.match(/Ran (\d+) tests?/i)
      if (code && !ran) return code[1] === '0' ? `✅ Command finished (exit 0)` : `❌ Command failed (exit ${code[1]})`
      if (ran) { const ok = /\bOK\b/.test(res) && !/FAILED|ERROR/.test(res); return ok ? `✅ Tests passed (${ran[1]} run)` : `❌ Tests failed (${ran[1]} run)` }
      if (/Traceback|FAILED|Error:|SyntaxError|ImportError/.test(res)) return `❌ Command failed: ${short(res.split('\n').filter(l => l.trim() && !/^\[(stderr|stdout)\]/.test(l)).slice(-1)[0], 90)}`
      return `✅ Command finished`
    }
    if (call.tool === 'write') return `✅ Saved \`${base(call.input?.file_path || call.input?.path)}\``
    if (/^(edit|multiedit|apply_patch|patch)$/.test(call.tool)) return `✅ Edited \`${base(call.input?.file_path || call.input?.path)}\``
    return null
  }
  if (ev.type === 'status' && ev.phase === 'step_start') return `🤔 Thinking (step ${ev.step})…`
  if (ev.type === 'info') return /continuing/.test(ev.text || '') ? `🔄 ${ev.text}` : `ℹ️ ${short(ev.text, 110)}`
  if (ev.type === 'warn' || ev.type === 'error') return `⚠️ ${short(ev.text, 110)}`
  return null
}
