// X writes change the account or spend money. The GUI adds the header only after a click.
const WRITES = new Set([
  '/api/x/post', '/api/x/reply', '/api/x/thread', '/api/x/dm', '/api/x/block', '/api/x/mute',
  '/api/x/spend', '/api/x/app', '/api/x/browser/settings', '/api/x/browser/publish',
])

export function xWriteBlocked(method, pathname, headers = {}) {
  if (method !== 'POST' || !WRITES.has(pathname)) return false
  return headers['x-aime-confirmed'] !== 'yes'
}
