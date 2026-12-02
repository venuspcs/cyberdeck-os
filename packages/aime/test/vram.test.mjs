// Host GPU query: inside Flatpak the flags must reach nvidia-smi, and the sandbox
// library path must not be forwarded. No GPU is required.
import assert from 'node:assert'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { spawnSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..')
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'aime-vram-'))
const bin = path.join(dir, 'bin')
const log = path.join(dir, 'spawn.log')
fs.mkdirSync(bin)
fs.writeFileSync(path.join(bin, 'flatpak-spawn'), `#!/bin/sh
printf '%s\\n' "$@" >> ${JSON.stringify(log)}
printf '\\n' >> ${JSON.stringify(log)}
mode="\${NVIDIA_MODE:-ok}"
if [ "\$mode" = fail ]; then
  echo 'NVML: library not found' >&2
  exit 1
fi
printf '7234, 8192\\n'
exit 0
`, { mode: 0o755 })

const emptyDrm = path.join(dir, 'drm-empty')
fs.mkdirSync(emptyDrm)
const env = {
  ...process.env,
  AIME_FLATPAK: '1',
  AIME_DATA_DIR: path.join(dir, 'data'),
  AIME_DRM_ROOT: emptyDrm,
  PATH: `${bin}:${process.env.PATH}`,
  NVIDIA_MODE: 'ok'
}
const run = extra => spawnSync(process.execPath, ['--input-type=module', '-e', `
import { memInfo, parseNvidiaFreeMiB } from ${JSON.stringify(path.join(ROOT, 'src/models.mjs'))}
const info = memInfo()
console.log(JSON.stringify({ info, parsed: parseNvidiaFreeMiB('7234 MiB\\n[N/A]\\n7000') }))
`], { env: { ...env, ...extra }, encoding: 'utf8' })

const ok = run({})
assert.equal(ok.status, 0, ok.stderr)
const got = JSON.parse(ok.stdout)
assert.deepEqual(got.parsed, [7234, 7000])
assert.equal(got.info.vramFreeGB, 7.1)
assert.equal(got.info.vramTotalGB, 8)
const spawned = fs.readFileSync(log, 'utf8')
assert.match(spawned, /--host/)
assert.match(spawned, /--env=LD_LIBRARY_PATH=/)
assert.match(spawned, /--env=LD_PRELOAD=/)
assert.match(spawned, /^--$/m)
assert.match(spawned, /nvidia-smi/)
assert.match(spawned, /--query-gpu=memory\.free,memory\.total/)
assert.match(spawned, /--format=csv,noheader,nounits/)
const installLog = fs.readFileSync(path.join(dir, 'data', 'logs', 'install.log'), 'utf8')
assert.match(installLog, /vram: flatpak=1/)
assert.match(installLog, /exit=0/)
assert.match(installLog, /stdout=7234/)

fs.writeFileSync(log, '')
const bad = run({ NVIDIA_MODE: 'fail' })
assert.equal(bad.status, 0, bad.stderr)
const failed = JSON.parse(bad.stdout)
assert.equal(failed.info.vramFreeGB, 0)
const failLog = fs.readFileSync(path.join(dir, 'data', 'logs', 'install.log'), 'utf8')
assert.match(failLog, /exit=1/)
assert.match(failLog, /NVML: library not found/)

const amd = path.join(dir, 'drm-amd')
const amdDev = path.join(amd, 'card0', 'device')
fs.mkdirSync(amdDev, { recursive: true })
const gib = 1024 ** 3
fs.writeFileSync(path.join(amdDev, 'mem_info_vram_total'), '0\n')
fs.writeFileSync(path.join(amdDev, 'mem_info_vram_used'), '0\n')
fs.writeFileSync(path.join(amdDev, 'mem_info_gtt_total'), String(8 * gib) + '\n')
fs.writeFileSync(path.join(amdDev, 'mem_info_gtt_used'), String(gib) + '\n')
const apu = run({ NVIDIA_MODE: 'fail', AIME_DRM_ROOT: amd, AIME_DATA_DIR: path.join(dir, 'amd-data') })
assert.equal(apu.status, 0, apu.stderr)
const amdInfo = JSON.parse(apu.stdout).info
assert.equal(amdInfo.gpuKind, 'apu')
assert.equal(amdInfo.vramFreeGB, 7)
assert.equal(amdInfo.vramTotalGB, 8)
assert.equal(amdInfo.gttFreeGB, 7)
console.log('PASS vram (host nvidia-smi argv, parse, failure log, and AMD GTT)')
