// Commands the agent must not run on its own. The bash shim calls this first.
const METADATA = /\b(chmod|chown|chgrp|chattr|setfattr|setfacl)\b/

// A weak model sometimes runs a template such as cd <project-dir> or git clone "". Refuse it with a clear reason.
const PLACEHOLDER = /<\s*(?:your[-_ ]?\w+|path(?:[-_ ]to[-_ ]\w+)?|file(?:name)?|dir(?:ectory)?|project(?:[-_ ]\w+)?|repo(?:[-_ ]url)?|url|name|value|placeholder|package|command|module|branch|version|port|host|user(?:name)?)\s*>|\{\{\s*\w+\s*\}\}|\bYOUR_[A-Z_]+\b|\b(?:cd|git clone|mkdir|cat|rm|cp|mv|python3?|node|npm (?:install|run))\s+(?:""|'')(?:\s|$)/i
// 2.0.2: a path with a {name} placeholder (mkdir -p ~/{app}, cd /home/user/{project}). Shell variables and {a,b} brace lists stay allowed.
const PATH_PLACEHOLDER = /(?:\/|\b(?:mkdir|cd|touch|cp|mv|rm|cat|ls)\s+(?:-\S+\s+)*)[^\s;|&'"]*(?<!\$)\{[A-Za-z_][\w-]*\}/
export function unfilledPlaceholder(command) {
  const text = String(command || '')
  return PLACEHOLDER.test(text) || PATH_PLACEHOLDER.test(text.split('\n')[0])
}

export function commandBlocked(command, { readOnly = false } = {}) {
  const text = String(command || '')
  if (/flatpak-spawn|dbus-send|\bbusctl\b|\bqdbus6?\b/.test(text)) return 'host bus'
  if (/\b(curl|wget)\b[\s\S]{0,200}\|\s*(sh|bash)\b/.test(text)) return 'pipe to shell'
  if (/127\.0\.0\.1:8765|localhost:8765/.test(text)) return 'local API'
  if (/\b(curl|wget)\b[\s\S]{0,120}(127\.0\.0\.1|localhost)/.test(text)) return 'loopback fetch'
  if (readOnly && METADATA.test(text)) return 'metadata change'
  if (unfilledPlaceholder(text)) return 'unfilled placeholder'
  return ''
}

if (process.argv[1] && process.argv[1].endsWith('commandpolicy.mjs') && process.argv[2]) {
  const why = commandBlocked(process.argv[2], { readOnly: process.env.AIME_READ_ONLY === '1' })
  if (why) {
    console.error(`AIME held this command for approval (${why}).`)
    process.exit(126)
  }
}
