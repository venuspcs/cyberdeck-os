// Commands the agent must not run on its own. The bash shim calls this first.
export function commandBlocked(command) {
  const text = String(command || '')
  if (/flatpak-spawn|dbus-send|\bbusctl\b|\bqdbus6?\b/.test(text)) return 'host bus'
  if (/\b(curl|wget)\b[\s\S]{0,200}\|\s*(sh|bash)\b/.test(text)) return 'pipe to shell'
  if (/127\.0\.0\.1:8765|localhost:8765/.test(text)) return 'local API'
  if (/\b(curl|wget)\b[\s\S]{0,120}(127\.0\.0\.1|localhost)/.test(text)) return 'loopback fetch'
  return ''
}

if (process.argv[1] && process.argv[1].endsWith('commandpolicy.mjs') && process.argv[2]) {
  const why = commandBlocked(process.argv[2])
  if (why) {
    console.error(`AIME held this command for approval (${why}).`)
    process.exit(126)
  }
}
