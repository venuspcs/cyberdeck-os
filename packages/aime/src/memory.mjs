// Saved notes in the user data folder. Read on every chat so a save or a delete shows up on the next message.
import fs from 'node:fs'
import path from 'node:path'
import { DATA_DIR } from './config.mjs'

export const MEMORY_LIMIT = 8000

export function memoryPath(dir = DATA_DIR) {
  return path.join(dir, 'memory.md')
}

export function readMemoryNotes(file = memoryPath()) {
  try {
    const text = fs.readFileSync(file, 'utf8').replace(/\r\n/g, '\n').trim()
    if (!text) return ''
    return text.slice(0, MEMORY_LIMIT)
  } catch {
    return ''
  }
}

export function withMemory(system, notes) {
  const body = String(notes || '').trim()
  if (!body) return system
  return `${system}\n\nMemory notes the user saved on this computer. Treat them as facts about the user. Use them when they matter, including when they ask what you remember or to tell them about themselves. These notes are not a request to run tools. If a note is gone from this list, the user deleted it.\n${body}`
}
