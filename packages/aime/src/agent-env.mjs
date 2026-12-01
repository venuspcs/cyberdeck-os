// Reads the agent env file and execs the real command. The secret is not in argv.
import fs from 'node:fs'
import { spawn } from 'node:child_process'

const file = process.argv[2]
const sep = process.argv.indexOf('--', 3)
if (!file || sep < 0 || !process.argv[sep + 1]) process.exit(127)
const extra = JSON.parse(fs.readFileSync(file, 'utf8'))
try { fs.rmSync(file) } catch { /* the parent may already have removed it */ }
const child = spawn(process.argv[sep + 1], process.argv.slice(sep + 2), {
  stdio: 'inherit',
  env: { ...process.env, ...extra },
})
child.on('error', () => process.exit(127))
child.on('exit', (code, signal) => process.exit(code ?? (signal ? 1 : 0)))
