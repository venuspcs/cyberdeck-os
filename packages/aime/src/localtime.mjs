// Wall-clock stamps for logs and the window. Always the machine's zone, never a trailing Zulu Z.

export function formatLocal(when = Date.now(), timeZone) {
  const date = new Date(when)
  if (Number.isNaN(date.getTime())) return ''
  const zone = timeZone || Intl.DateTimeFormat().resolvedOptions().timeZone
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: zone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hourCycle: 'h23',
    timeZoneName: 'short',
  }).formatToParts(date)
  const get = type => parts.find(p => p.type === type)?.value || ''
  const name = get('timeZoneName')
  return `${get('year')}-${get('month')}-${get('day')} ${get('hour')}:${get('minute')}:${get('second')} ${name}`.trim()
}

export function formatDuration(startMs, endMs) {
  const start = Number(startMs)
  const end = Number(endMs)
  if (!start || !end || end < start) return ''
  let secs = Math.round((end - start) / 1000)
  const h = Math.floor(secs / 3600)
  secs -= h * 3600
  const m = Math.floor(secs / 60)
  const s = secs - m * 60
  if (h) return `${h}h ${m}m ${s}s`
  if (m) return `${m}m ${s}s`
  return `${s}s`
}
