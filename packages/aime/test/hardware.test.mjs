import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { buildProfile, cpuFromProc, nvidiaFromCsv, amdFromSysfs, stepCheck, openCheck, thermalGuard, verifyBuffer, unsafeAfterCrash, limitsFrom, openLog, CHECK_TIERS, profileText, swapFromProc, applyLiveSwap, refreshVolatile } from '../src/hardware.mjs'
import { machineFits } from '../src/balance.mjs'

const cpuinfo = 'processor\t: 0\nmodel name\t: Test CPU\nprocessor\t: 1\n'
assert.equal(cpuFromProc(cpuinfo).threads, 2)
assert.equal(cpuFromProc(cpuinfo).model, 'Test CPU')

const profile = buildProfile({
  cpuinfo,
  meminfo: 'MemTotal: 33554432 kB\nMemAvailable: 16777216 kB\n',
  swaps: 'Filename Type Size Used Priority\n/dev/zram0 partition 8000000 0 100\n',
  nvidiaCsv: 'NVIDIA GeForce RTX 3060 Ti, 8192, 4096, 4, 16, 200, 70, 1800, 0\n',
  hwmon: [{ name: 'k10temp', temps: { temp1_input: '48000' } }],
  now: 1000,
})
assert.equal(profile.cpu.threads, 2)
assert.equal(profile.ram.totalGB, 32)
assert.equal(profile.swap.zram, true)
assert.equal(profile.gpus[0].vendor, 'nvidia')
assert.equal(profile.gpus[0].vramTotalGB, 8)
assert.equal(profile.gpus[0].pcie, 'Gen4 x16')
assert.equal(profile.gpus[0].powerLimitW, 200)
assert.equal(profile.temps.cpuC, 48)
assert.equal(profile.temps.gpuC, 70)
assert.match(profileText(profile), /RTX 3060 Ti/)
const stale = buildProfile({
  cpuinfo,
  meminfo: 'MemTotal: 33554432 kB\nMemAvailable: 16777216 kB\n',
  swaps: 'Filename Type Size Used Priority\n',
})
assert.match(profileText(stale), /No swap or zram/)
const zram = swapFromProc('Filename Type Size Used Priority\n/dev/zram0 partition 8000000 0 100\n')
const refreshed = applyLiveSwap(stale, zram)
assert.equal(refreshed.swap.zram, true)
assert.match(profileText(refreshed), /including zram/)
assert.equal(refreshVolatile(stale, { swap: zram, temps: { cpuC: 40 } }).swap.zram, true)
assert.equal(nvidiaFromCsv(''), null)
const apu = amdFromSysfs({ discrete: false, vramTotal: 0, vramUsed: 0, gttTotal: 8 * 1024 ** 3, gttUsed: 1024 ** 3, model: 'AMD APU' })
assert.equal(apu.vramFreeGB, 7)
assert.equal(apu.vramTotalGB, 8)
assert.equal(apu.gttFreeGB, 7)

let state = openCheck(0)
state = stepCheck(state, { cpuC: 96, gpuC: 40 }, 1000)
assert.equal(state.done, true)
assert.equal(state.aborted.tier, 'cpu')
assert.match(state.aborted.reasons.join(' '), /95/)

state = openCheck(0)
state = stepCheck(state, { cpuC: 40, gpuC: 90 }, 1000)
assert.match(state.aborted.reasons.join(' '), /85/)
state = openCheck(0)
state = stepCheck(state, { cpuC: 40, gpuC: 40, xid: 'NVRM: Xid 31' }, 1000)
assert.match(state.aborted.reasons.join(' '), /Xid/)
state = openCheck(0)
state = stepCheck(state, { cpuC: 40, gpuC: 40, verifyOk: false }, 1000)
assert.match(state.aborted.reasons.join(' '), /verify/)
state = openCheck(0)
state = stepCheck(state, { cpuC: 40, gpuC: 40, throttling: true }, 1000)
assert.match(state.aborted.reasons.join(' '), /throttl/)

const cpuTier = CHECK_TIERS[0]
let walk = openCheck(0)
walk = stepCheck(walk, { cpuC: 50, gpuC: 50 }, cpuTier.ms)
assert.equal(walk.tierIndex, 1)
assert.deepEqual(walk.passed, ['cpu'])

const crashed = unsafeAfterCrash('gpu-8k')
assert.equal(crashed.uncleanTier, 'gpu-8k')
assert.equal(crashed.limits.maxContext, 2048)
assert.equal(limitsFrom(['cpu', 'ram', 'gpu-2k', 'gpu-8k', 'gpu-16k']).maxParallelModels, 2)

const buf = new Uint8Array([7, 7, 7])
assert.equal(verifyBuffer(buf, 7), true)
buf[1] = 1
assert.equal(verifyBuffer(buf, 7), false)

const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'aime-hw-'))
const calls = { fsync: 0 }
const fakeFs = {
  mkdirSync() {},
  openSync() { return 3 },
  writeSync(_fd, line) { fs.appendFileSync(path.join(dir, 'log'), line) },
  fsyncSync() { calls.fsync += 1 },
  closeSync() {},
}
const log = openLog(path.join(dir, 'log'), fakeFs)
log.write('one sample')
assert.equal(calls.fsync, 1)
assert.match(fs.readFileSync(path.join(dir, 'log'), 'utf8'), /one sample/)

let guard = thermalGuard([], { t: 0, cpuC: 91, gpuC: 70 })
guard = thermalGuard(guard.history, { t: 11000, cpuC: 92, gpuC: 70 })
assert.equal(guard.pause, true)
assert.equal(guard.parallelism, 1)
guard = thermalGuard([], { t: 0, gpuC: 84, cpuC: 40 })
guard = thermalGuard(guard.history, { t: 4000, gpuC: 84, cpuC: 40 })
assert.equal(guard.pause, false)

const hot = { name: 'desktop', gpuKind: 'nvidia', vramTotalGB: 8, vramFreeGB: 8, ramFreeGB: 32, swap: true, limits: { maxVramFraction: 0.5, maxParallelModels: 1, maxContext: 2048 } }
assert.equal(machineFits(hot, { sizeGB: 2, paramsB: 3, context: 4096 }).ok, false)
assert.equal(machineFits(hot, { sizeGB: 2, paramsB: 3, context: 1024 }, 1).ok, false)
console.log('PASS hardware')
