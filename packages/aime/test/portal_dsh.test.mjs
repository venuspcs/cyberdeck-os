// The portal sandbox PATH does not include Node. dsh is #!/usr/bin/env node, so the
// wrap must exec the absolute node binary. The sub-sandbox argv never asks for the host.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { spawnSync } from 'node:child_process'

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'aime-portal-'))
process.env.AIME_FLATPAK = '1'
process.env.AIME_BUNDLED_NODE_MODULES = path.join(tmp, 'nm')
const bin = path.join(process.env.AIME_BUNDLED_NODE_MODULES, '.bin')
fs.mkdirSync(bin, { recursive: true })
const dsh = path.join(bin, 'dsh')
fs.writeFileSync(dsh, '#!/usr/bin/env node\nconsole.log("dsh-entry")\n', { mode: 0o755 })

const { hostCmd } = await import('../src/deps.mjs')
const { portalSandboxArgv } = await import('../src/agentsandbox.mjs')
const [cmd, args] = hostCmd('dsh', ['--json'])
assert.equal(cmd, process.execPath)
assert.equal(args[0], dsh)
const work = path.join(tmp, 'work')
const argv = portalSandboxArgv(cmd, args, { projectDir: work, socketPath: path.join(work, '.aime', 'llm.sock') })
for (const flag of ['--host', 'allow-dbus', 'share-network']) {
  assert.equal(argv.some(part => part === flag || part.includes(flag)), false, flag)
}
assert.equal(argv.includes('--sandbox'), true)
assert.equal(argv.includes('--no-network'), true)
assert.equal(argv.includes('--env=PATH=/app/node/bin:/app/bin:/usr/bin'), true)

const dash = argv.indexOf('--')
const child = spawnSync(argv[dash + 1], argv.slice(dash + 2), {
  encoding: 'utf8',
  env: { ...process.env, PATH: '/usr/bin:/bin' },
})
assert.equal(child.status, 0, child.stderr)
assert.match(child.stdout, /dsh-entry/)
const direct = spawnSync(dsh, ['--json'], { encoding: 'utf8', env: { ...process.env, PATH: '/usr/bin:/bin' } })
assert.notEqual(direct.status, 0)
console.log('PASS portal dsh')
