// Pure job and chat text. No sockets, no files, no model calls.

export function goRequest(text) {
  const t = String(text || '').trim()
  if (/^\/?(?:go ahead|please do(?: it)?|do it|proceed|start(?: now)?|ok(?:ay)?|yes|y)\s*[.!]*$/i.test(t)) return { go: true, model: '' }
  const named = t.match(/^\/?go\s+(?:with\s+)?([\w.:/-]+)\s*[.!]*$/i)
  if (named && !/^ahead$/i.test(named[1])) return { go: true, model: named[1] }
  if (/^\/?go\s*[.!]*$/i.test(t)) return { go: true, model: '' }
  return null
}

const OFFER = /\b(?:i(?:'ll| will)|i can|let me|want me to)\b/i
const BUILD = /\b(?:build|create|write|make|code|implement|set up)\b/i
function messageText(message) {
  if (typeof message?.content === 'string') return message.content
  if (Array.isArray(message?.content)) return message.content.map(part => part?.text || '').join('\n')
  return ''
}
// The last assistant turn offered to build something, and this message approves it.
export function taskFromOffer(messages, approval = '') {
  const list = Array.isArray(messages) ? messages : []
  const lastAssistant = [...list].reverse().find(m => m?.role === 'assistant' && messageText(m).trim())
  const said = messageText(lastAssistant)
  if (!OFFER.test(said) || !BUILD.test(said)) return ''
  const skip = String(approval || '').trim()
  const prior = [...list].reverse().find(m => m?.role === 'user' && messageText(m).trim() && messageText(m).trim() !== skip)
  return messageText(prior).trim()
}
export function wantsNewProject(text) {
  return /\bnew project\b/i.test(String(text || ''))
}

export function statusRequest(text) {
  const t = String(text || '').trim()
  if (/^(?:what(?:'s| is) going on|what are you doing)\s*[?.!]*$/i.test(t)) return { kind: 'active' }
  const ofProj = t.match(/^\/?(?:status|progress)\s+of\s+(?:the\s+)?(?:project\s+)?(.+?)\s*[?.!]*$/i)
  if (!ofProj) return null
  const name = ofProj[1].trim().replace(/^["']|["']$/g, '')
  if (/^[0-9a-f]{6,36}$/i.test(name)) return { kind: 'job', id: name }
  return { kind: 'project', project: name }
}

export function chooseGoModel(chain, modelText, nodeName = 'local') {
  const text = String(modelText || '').trim()
  const current = Array.isArray(chain) ? chain.filter(Boolean) : []
  if (!text) {
    const first = current[0]
    return { chain: current, model: first ? { provider: first.provider, model: first.model } : null }
  }
  const slash = text.indexOf('/')
  let provider = slash > 0 ? text.slice(0, slash) : 'ollama'
  const model = slash > 0 ? text.slice(slash + 1) : text
  if (provider === 'auto' || provider === 'aime' || provider === 'aime-agent') provider = 'ollama'
  const entry = { ...(current[0] || {}), provider, model, node: nodeName }
  const rest = current.filter(c => !(c.model === model && (c.provider === provider || c.node === nodeName)))
  return { chain: [entry, ...rest], model: { provider, model } }
}

export function dedupeChain(chain) {
  const seen = new Set()
  const out = []
  for (const c of chain || []) {
    if (!c?.model) continue
    const key = `${c.provider || ''}|${c.model}|${c.node || ''}`
    if (seen.has(key)) continue
    seen.add(key)
    out.push(c)
  }
  return out
}

// A project-override line is a log line. It is not part of the reply.
export function chatPrefix(text) {
  if (/Project override:/.test(String(text || ''))) return ''
  return text || ''
}

export function tidySummary(text) {
  let t = String(text || '').replace(/\s+$/, '')
  const marks = t.match(/\*\*/g) || []
  if (marks.length % 2 === 1) t = t.slice(0, t.lastIndexOf('**')).replace(/\s+$/, '')
  return t.trim()
}

export function summaryWithSteps(text, doneSteps) {
  let tidy = tidySummary(text)
  tidy = tidy.replace(/\n+(?:\*\*)?(?:Next steps|Steps(?:\s+I\s+will\s+(?:take|do))?)(?:\*\*)?:?[\s\S]*$/i, '').trim()
  const done = [...new Set((doneSteps || []).map(s => String(s || '').trim()).filter(Boolean))]
  if (!done.length) return tidy
  return `${tidy}\n\n**Steps finished**\n${done.map(s => `- ${s}`).join('\n')}`
}

export function formatJobLog(job, stamp = value => value) {
  const j = job || {}
  const model = j.model ? `${j.model.provider || ''}/${j.model.model || ''}` : ''
  const when = value => (value ? stamp(value) : '')
  const events = (j.events || []).map(e => `${e.at ? when(e.at) + ' ' : ''}[${e.type || 'info'}] ${e.text || ''}`)
  const result = j.result || (j.status === 'error' ? '(no result was recorded)' : '')
  return [
    `job ${j.id || ''}`,
    `project ${j.project || ''}`,
    `status ${j.status || ''}`,
    ...(j.started ? [`started ${when(j.started)}`] : []),
    ...(j.ended ? [`ended ${when(j.ended)}`] : []),
    `model ${model}`,
    `task ${j.task || ''}`,
    '',
    ...events,
    '',
    result ? `result:\n${result}` : '',
  ].filter(line => line !== undefined).join('\n').replace(/\n{3,}/g, '\n\n').trim() + '\n'
}

export function jobLogName(id) {
  const clean = String(id || '').replace(/[^0-9a-z-]/gi, '')
  return `job-${clean}.log`
}

export const LIGHT_PEER_TIMEOUT_MS = 300000   // 2.0.1: CPU-only peers (Mini) need longer to load a cold model

export function activeJobReport(job) {
  if (!job) return 'Nothing is running.'
  const id8 = String(job.id || '').slice(0, 8)
  const model = job.model ? `${job.model.provider || ''}/${job.model.model || ''}` : 'no model yet'
  const waiting = job.awaiting ? ' Waiting for you: press Go or pick a model.' : ''
  const last = [...(job.events || [])].reverse().find(e => e?.text && e.type !== 'text')
  return `Job ${id8} on ${job.project || 'this project'} is ${job.status || 'unknown'}.${waiting} Model ${model}. ${last?.text || job.task || ''}`.trim()
}
