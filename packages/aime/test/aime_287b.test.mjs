// AIME 2.8.7: CUDA add-on only for NVIDIA on x86_64; image making hidden on ARM
import assert from 'node:assert/strict'
import fs from 'node:fs'
import * as A from '../src/addons.mjs'
import * as L from '../src/llamacpp.mjs'
const ids = (arch) => A.catalog(arch).map(a => a.id)
assert.ok(!ids('x86_64').includes('cuda-engine'), 'no CUDA offer without an NVIDIA driver (box)')
assert.ok(!ids('aarch64').includes('cuda-engine'))
assert.ok(!ids('aarch64').includes('sd-engine') && !ids('aarch64').includes('sd-model'), 'images hidden on ARM')
assert.ok(ids('x86_64').includes('sd-engine'))
assert.equal(A.nvidiaCudaOk('aarch64', [{ name: 'x' }]), false)
assert.equal(A.imagesHidden('aarch64'), true); assert.equal(A.imagesHidden('x86_64'), false)
const env = L.cudaEnv('/s/Addons/cuda-engine/llama-b1/llama-server', {})
assert.match(env.LD_LIBRARY_PATH, /^\/s\/Addons\/cuda-engine\/llama-b1/)
const e = new L.Engine({ bin: '/app/bin/llama-server' })
assert.equal(e.backend(), 'vulkan'); e.useCuda('/c/llama-server'); assert.equal(e.backend(), 'cuda'); e.cudaFailed = 'x'; e.useCuda('/c/llama-server'); assert.equal(e.backend(), 'vulkan')
const bp = fs.readFileSync(new URL('../desktop/botspage.py', import.meta.url), 'utf8'); assert.match(bp, /if not ARM_NO_IMAGES:/)
assert.match(fs.readFileSync(new URL('../desktop/extraspage.py', import.meta.url), 'utf8'), /images'\) is False/)
console.log('aime_287b ok')
