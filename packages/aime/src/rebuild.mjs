// Rebuild an app or a website from a reference, a screenshot description, or a written spec.
// The mark keeps the request on the coding-agent path even when the wording looks like a question.

export const REBUILD_MARK = 'AIME REBUILD'

export const REBUILD_RULES = 'Rebuild rules: the reference, screenshot description, or spec is the source of truth. Recreate the screens, wording, and structure in this project. Do not add pages or features that are not in the reference. Write the files with your tools. When a screenshot description is included, match the layout it describes. '

export function isRebuildRequest(text) {
  const t = String(text || '')
  if (t.includes(REBUILD_MARK)) return true
  return /\b(rebuild|recreate|replicate|clone)\b/i.test(t) && /\b(app|application|website|site|page|ui|screenshot|spec|reference|design|layout)\b/i.test(t)
}

export function rebuildTask({ request = '', spec = '', fileName = '', fileText = '', screenshot = '' } = {}) {
  const parts = [REBUILD_MARK]
  const specText = String(spec || '').trim()
  const fileBody = String(fileText || '').trim()
  const shot = String(screenshot || '').trim()
  if (specText) parts.push('Spec:\n' + specText)
  if (fileName || fileBody) parts.push(`Reference file ${fileName || 'reference'}:\n` + fileBody)
  if (shot) parts.push('Screenshot description:\n' + shot)
  parts.push('Request:\n' + (String(request || '').trim() || 'Rebuild this as a local project.'))
  return parts.join('\n\n')
}
