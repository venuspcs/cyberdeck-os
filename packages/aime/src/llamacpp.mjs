// 2.6.0: bundled llama.cpp engine (llama-server). Runs GGUF models, including ones Ollama already downloaded,
// with the fast-storage plan: memory-mapped weights, MoE experts streamed from NVMe/SSD/Optane with hot experts
// kept in RAM by the page cache, GPU offload through Vulkan, and prompt caches saved to disk (slot save/restore).
// Ollama stays the default engine; this one is started on demand and listens on loopback only.
import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os'; import { spawn, spawnSync } from 'node:child_process'; import { randomBytes } from 'node:crypto'

export const ENGINE_PORT = 8081
// 2.8.7: optional CUDA engine downloaded in Extras. Used instead of the bundled Vulkan engine when installed; Vulkan stays the fallback.
export function cudaEnv(bin, env = process.env) {
  const dir = path.dirname(bin); const libs = [dir]
  const walk = (d, depth) => { if (depth > 3) return; let es = []; try { es = fs.readdirSync(d, { withFileTypes: true }) } catch {} for (const e of es) if (e.isDirectory()) { libs.push(path.join(d, e.name)); walk(path.join(d, e.name), depth + 1) } }
  walk(dir, 0)
  // 2.8.7: the CUDA runtime (cudart, cuBLAS) unpacks next to the engine folder, not under it. Add the whole add-on folder.
  const root = path.dirname(dir); if (fs.existsSync(path.join(root, 'addon.json'))) { libs.push(root); walk(root, 0) }
  try { const gl = '/usr/lib/' + (process.arch === 'arm64' ? 'aarch64' : 'x86_64') + '-linux-gnu/GL'; for (const n of fs.readdirSync(gl)) if (n.startsWith('nvidia-')) libs.push(path.join(gl, n, 'lib')) } catch {}
  return { ...env, LD_LIBRARY_PATH: [...new Set(libs)].join(':') + (env.LD_LIBRARY_PATH ? ':' + env.LD_LIBRARY_PATH : '') }
}
export function findBinary(env = process.env) {
  for (const p of [env.AIME_LLAMA_SERVER, '/app/bin/llama-server', '/usr/local/bin/llama-server', '/usr/bin/llama-server']) if (p && fs.existsSync(p)) return p
  return ''
}
export function ollamaRoots(home = os.homedir(), env = process.env) {
  return [...new Set([env.OLLAMA_MODELS, path.join(home, '.ollama', 'models'), '/usr/share/ollama/.ollama/models', '/run/host/usr/share/ollama/.ollama/models'].filter(Boolean))]   // 2.6.1: the system Ollama's folder is seen at /run/host inside the Flatpak
}
// "qwen3:8b" or "hf.co/unsloth/X-GGUF:Q4_K_M" -> path of the GGUF blob Ollama stored.
export function ollamaGguf(name, roots = ollamaRoots()) {
  let n = String(name || '').replace(/^ollama\//, ''); let tag = 'latest'
  const c = n.lastIndexOf(':'); if (c > n.lastIndexOf('/')) { tag = n.slice(c + 1); n = n.slice(0, c) }
  const rel = n.includes('/') ? (n.split('/').length === 2 ? path.join('registry.ollama.ai', n) : n) : path.join('registry.ollama.ai', 'library', n)
  for (const r of roots) {
    try {
      const man = JSON.parse(fs.readFileSync(path.join(r, 'manifests', rel, tag), 'utf8'))
      const layer = (man.layers || []).find(l => l.mediaType === 'application/vnd.ollama.image.model')
      if (!layer) continue
      const f = path.join(r, 'blobs', layer.digest.replace(':', '-'))
      if (fs.existsSync(f)) return { file: f, sizeGB: +(layer.size / 1e9).toFixed(2) }
    } catch { /* not in this root */ }
  }
  return null
}
export function engineArgs({ gguf, port = ENGINE_PORT, ctx = 8192, plan = null, threads = 0 }) {
  const a = ['-m', gguf, '--host', '127.0.0.1', '--port', String(port), '-c', String(ctx), '--jinja', '--parallel', '1']
  if (threads) a.push('-t', String(threads))
  for (const x of plan?.llamaArgs || ['-ngl', '999']) a.push(x)
  return a
}
// What the log says about the GPU (Vulkan device and layers offloaded).
export function gpuFromLog(text) {
  const t = String(text || '')
  const dev = (t.match(/ggml_vulkan: 0 = ([^\n|]+)/) || [])[1]?.trim() || ''
  const off = t.match(/offloaded (\d+)\/(\d+) layers to GPU/)
  return { device: dev, layers: off ? +off[1] : 0, total: off ? +off[2] : 0, usesGpu: !!dev && (!!off ? +off[1] > 0 : /Vulkan\d? model buffer size/.test(t)) }
}

// 2.7.0: GPU name from llama-server --list-devices (the run log no longer prints it at normal verbosity).
export function parseDevices(text) {
  return [...String(text || '').matchAll(/^\s*(\w+?\d+): (.+?) \((\d+) MiB, (\d+) MiB free\)/gm)].map(m => ({ id: m[1], name: m[2].trim(), totalMiB: +m[3], freeMiB: +m[4] }))
}
export function listDevices(bin = findBinary(), env = undefined) {
  if (!bin) return []
  try { const r = spawnSync(bin, ['--list-devices'], { encoding: 'utf8', timeout: 20000, env }); return parseDevices((r.stdout || '') + (r.stderr || '')) } catch { return [] }
}
export function gpuStatus(devices, args = []) {
  const i = args.indexOf('-ngl'); const ngl = i >= 0 ? args[i + 1] : '0'
  const dev = devices[0]; const ot = args.includes('-ot')
  if (!dev || ngl === '0' || /^0+%?$/.test(String(ngl))) return { device: dev?.name || '', layers: 'none (CPU)', usesGpu: false }   // 2.8.0: Intel showed "0%"
  if (/%$/.test(String(ngl))) return { device: dev.name, layers: ngl + ' of layers', usesGpu: true }
  return { device: dev.name, layers: ngl === '999' ? (ot ? 'all (experts on CPU)' : 'all') : ngl, usesGpu: true }
}
// 2.7.0: which engine should run a model: Ollama when it fits normally, llama.cpp when it must stream from a drive.
export function pickEngine(plan, { engineAvailable = true } = {}) {
  if (!plan?.runs) return { engine: 'none', why: (plan?.notes || []).join(' ') || 'too big for this machine' }
  if (!engineAvailable) return { engine: 'ollama', why: 'llama.cpp engine not in this build' }
  if (plan.mode === 'moe-stream' || plan.mode === 'mmap-stream') return { engine: 'llamacpp', why: 'model is bigger than memory; llama.cpp streams it from the drive' }
  return { engine: 'ollama', why: 'fits in memory; Ollama (default) runs it' }
}
// 2.7.0: Hugging Face GGUF download straight into AIME's engine models folder (https, huggingface.co only).
export function hfUrl(repo, file) {
  if (!/^[\w.-]+\/[\w.-]+$/.test(String(repo || '')) || !/^[\w./-]+\.gguf$/i.test(String(file || '')) || String(file).includes('..') || String(repo).split('/').some(s => /^\.+$/.test(s))) throw new Error('give a Hugging Face repo like owner/name and a .gguf file name')
  return 'https://huggingface.co/' + repo + '/resolve/main/' + file.split('/').map(encodeURIComponent).join('/')
}
export const hfJobs = new Map()
const hfCtl = new Map()   // dest -> { ctl, st }: running downloads that can be cancelled (2.8.3)
// 2.8.3: stop a running Hugging Face download and delete its partial file. No arguments = stop all of them.
export function hfCancel(repo = '', file = '') {
  const done = []
  for (const [dest, { ctl, st }] of [...hfCtl]) {
    if ((repo && st.repo !== repo) || (file && st.file !== file)) continue
    st.cancelled = true; try { ctl.abort() } catch {}
    try { fs.rmSync(dest + '.part', { force: true }) } catch {}
    hfJobs.delete(dest); done.push(st.file)
  }
  return done
}
export async function hfDownload(repo, file, dir, { fetchImpl = fetch } = {}) {
  const url = hfUrl(repo, file); fs.mkdirSync(dir, { recursive: true })
  const dest = path.join(dir, repo.replace('/', '__') + '__' + path.basename(file)), part = dest + '.part'
  if (hfCtl.has(dest)) throw new Error('that file is already downloading')
  const st = { repo, file, dest, got: 0, total: 0, done: false, error: '' }; hfJobs.set(dest, st)
  const ctl = new AbortController(); hfCtl.set(dest, { ctl, st }); let out = null
  try {
    const r = await fetchImpl(url, { redirect: 'follow', signal: ctl.signal }); if (!r.ok) throw new Error('Hugging Face HTTP ' + r.status)
    st.total = +r.headers.get('content-length') || 0
    out = fs.createWriteStream(part)
    for await (const c of r.body) { if (st.cancelled) throw new Error('cancelled'); st.got += c.length; if (!out.write(c)) await new Promise(res => out.once('drain', res)) }
    if (st.cancelled) throw new Error('cancelled')
    await new Promise((res, rej) => out.end(e => e ? rej(e) : res()))
    const head = Buffer.alloc(4); const fd = fs.openSync(part, 'r'); fs.readSync(fd, head, 0, 4, 0); fs.closeSync(fd)
    if (head.toString('latin1') !== 'GGUF') throw new Error('downloaded file is not a GGUF model')
    fs.renameSync(part, dest); st.done = true
  } catch (e) { st.error = st.cancelled ? 'cancelled' : String(e?.message || e); try { out && out.destroy() } catch {} try { fs.rmSync(part, { force: true }) } catch {} }
  finally { hfCtl.delete(dest); if (st.cancelled) hfJobs.delete(dest) }
  return st
}

export class Engine {
  constructor({ bin = findBinary(), logDir = os.tmpdir(), port = ENGINE_PORT, spawnImpl = spawn } = {}) { Object.assign(this, { bin, logDir, port, spawnImpl }); this.proc = null; this.state = { running: false }; this.cudaBin = ''; this.cudaFailed = '' }
  // Pick the CUDA engine when it is installed and has not failed; otherwise the bundled Vulkan engine.
  useCuda(cudaBin) { const want = cudaBin && !this.cudaFailed ? cudaBin : ''; this.cudaBin = cudaBin || ''; const next = want || findBinary(); if (next !== this.bin) { this.bin = next; this._dev = null } return this.backend() }
  backend() { return this.cudaBin && this.bin === this.cudaBin ? 'cuda' : 'vulkan' }
  get base() { return 'http://127.0.0.1:' + this.port }
  devices() { return (this._dev ||= listDevices(this.bin, this.backend() === 'cuda' ? cudaEnv(this.bin) : undefined)) }
  status() { return { backend: this.backend(), cudaInstalled: !!this.cudaBin, cudaFailed: this.cudaFailed || undefined, available: !!this.bin, ...this.state, gpu: this.state.running ? gpuStatus(this.devices(), this.state.args || []) : { device: this.devices()[0]?.name || '', layers: 'none', usesGpu: false } } }
  log() { try { return fs.readFileSync(path.join(this.logDir, 'llama-server.log'), 'utf8').slice(-200000) } catch { return '' } }
  async start({ model, gguf, plan, ctx = 8192, cacheDir = '' }) {
    if (!this.bin) throw new Error('llama.cpp engine is not in this build')
    await this.stop()
    fs.mkdirSync(this.logDir, { recursive: true }); if (cacheDir) fs.mkdirSync(cacheDir, { recursive: true })
    const p2 = plan ? { ...plan, llamaArgs: [...plan.llamaArgs] } : null
    if (cacheDir && p2 && !p2.llamaArgs.includes('--slot-save-path')) p2.llamaArgs.push('--slot-save-path', cacheDir)
    this.apiKey = randomBytes(24).toString('hex')
    const args = engineArgs({ gguf, port: this.port, ctx, plan: p2 })
    const shownArgs = [...args]; args.push('--api-key', this.apiKey)   // 2.7.0 security: no unauthenticated local API (browser pages could reach it)
    const out = fs.openSync(path.join(this.logDir, 'llama-server.log'), 'w')
    this.proc = this.spawnImpl(this.bin, args, { stdio: ['ignore', out, out], detached: false, env: this.backend() === 'cuda' ? cudaEnv(this.bin) : undefined })
    this.state = { running: true, ready: false, model, gguf, mode: plan?.mode || 'gpu', args: shownArgs, startedAt: Date.now(), cacheDir }
    this.proc.on('exit', code => { this.state = { ...this.state, running: false, ready: false, exitCode: code }; this.proc = null })
    for (let i = 0; i < 240 && this.proc; i++) {
      try { const r = await fetch(this.base + '/health', { signal: AbortSignal.timeout(1500) }); if (r.ok) { this.state.ready = true; break } } catch {}
      await new Promise(r => setTimeout(r, 500))
    }
    if (!this.state.ready && this.backend() === 'cuda') {   // 2.8.7: CUDA failed, fall back to the bundled Vulkan engine
      const why = this.log().slice(-300).replace(/\s+/g, ' '); await this.stop(); this.cudaFailed = why || 'did not start'; this.bin = findBinary(); this._dev = null
      return this.start({ model, gguf, plan, ctx, cacheDir })
    }
    if (!this.state.ready) { const tail = this.log().slice(-600); await this.stop(); throw new Error('llama-server did not start: ' + tail) }
    return { ...this.status(), backend: this.backend(), cudaFailed: this.cudaFailed || undefined }
  }
  async stop() {
    if (this.proc) { const p = this.proc; p.kill('SIGTERM'); await new Promise(r => { const t = setTimeout(() => { try { p.kill('SIGKILL') } catch {} r() }, 4000); p.once('exit', () => { clearTimeout(t); r() }) }) }
    this.proc = null; this.state = { ...this.state, running: false, ready: false }
  }
  // Prompt (KV) cache on disk: llama-server writes the slot state into --slot-save-path.
  async slot(action, name) {
    if (!this.state.ready) throw new Error('engine is not running')
    const file = String(name || 'chat').replace(/[^A-Za-z0-9._-]/g, '_').slice(0, 80) + '.bin'
    const r = await fetch(this.base + '/slots/0?action=' + action, { method: 'POST', headers: { 'content-type': 'application/json', authorization: 'Bearer ' + this.apiKey }, body: JSON.stringify({ filename: file }), signal: AbortSignal.timeout(120000) })
    const j = await r.json().catch(() => ({}))
    if (!r.ok) throw new Error(j?.error?.message || ('slot ' + action + ' failed: HTTP ' + r.status))
    return { file, ...j }
  }
}
