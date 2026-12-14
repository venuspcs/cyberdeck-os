// AIME 2.8.5: add-ons the person downloads inside the app (never bundled): tools, engines, models, map viewer.
// Everything goes under the save folder picked on first run (<save>/Addons/<id>), never the home folder by default.
import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os';
import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { procNvidiaGpus } from './nvidia.mjs'

const ARCH = process.arch === 'arm64' ? 'aarch64' : 'x86_64'
// Pinned sources. Size is read from the server before anything is written.
// 2.8.7: CUDA is offered only on x86_64 with an NVIDIA card whose kernel driver is loaded (/proc/driver/nvidia/gpus lists it).
export function nvidiaCudaOk(arch = ARCH, gpus = null) {
  if (arch !== 'x86_64') return false
  try { if (!/NVIDIA/i.test(fs.readFileSync(process.env.AIME_NVIDIA_VERSION || '/proc/driver/nvidia/version', 'utf8'))) return false } catch { return false }
  return (gpus || procNvidiaGpus()).length > 0
}
export const imagesHidden = (arch = ARCH) => arch === 'aarch64'   // 2.8.7: no image making on ARM
const CUDA_TAG = 'b13171'
// 2.8.7 security: every pinned download is checked against its SHA-256 before it is used. The GeoNames town list changes daily and is not pinned.
export const SHA256 = {
  'https://download.kiwix.org/release/kiwix-tools/kiwix-tools_linux-aarch64-musl-3.8.2.tar.gz': '87292a760c115ada0d185d76a15626247b447809cbc67ded623c9629283b2ae2',
  'https://download.kiwix.org/release/kiwix-tools/kiwix-tools_linux-x86_64-musl-3.8.2.tar.gz': '6a09e5e054b606f03d1705cfca4ddab90cb2417c9effeb8382acb6066843e1fa',
  'https://github.com/ggml-org/llama.cpp/releases/download/b13171/cudart-llama-b13171-bin-ubuntu-cuda-12.8-x64.tar.gz': 'ae71fc04fd352174d58f64280ffec8fef0b082e78abab54cf32b711581878699',
  'https://github.com/ggml-org/llama.cpp/releases/download/b13171/llama-b13171-bin-ubuntu-cuda-12.8-x64.tar.gz': 'cf3216ad10c759152cefae78fd99ed06c3463a0fbe0ca90d03acf237cf666742',
  'https://github.com/leejet/stable-diffusion.cpp/releases/download/master-1239-786ac39/sd-master-786ac39-bin-Linux-Ubuntu-24.04-x86_64-vulkan.zip': '3be2e5200973ac3906ddb4259828820064142d5310d6626b1964d8c2e98a39ba',
  'https://github.com/protomaps/go-pmtiles/releases/download/v1.31.2/go-pmtiles_1.31.2_Linux_arm64.tar.gz': 'f8bd47e7ea866863489cad588fbaf2f31f42e5821f7a03f009b3769f05801cb1',
  'https://github.com/protomaps/go-pmtiles/releases/download/v1.31.2/go-pmtiles_1.31.2_Linux_x86_64.tar.gz': '3ed7dbf4ec2e6dfe5e25b6f70d1ffc932729f93c86db353bf514dd71010a312f',
  'https://huggingface.co/second-state/stable-diffusion-v1-5-GGUF/resolve/main/stable-diffusion-v1-5-pruned-emaonly-Q4_0.gguf': 'b8944e9fe0b69b36ae1b5bb0185b3a7b8ef14347fe0fa9af6c64c4829022261f',
  'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Medium/0-255.pbf': 'ba2f0118dd024e3041b158e5f9eb49bc0a658019f53f458e9f5c0b8efcd79b91',
  'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Medium/256-511.pbf': 'd5e801a1a5b1d409d3298c3a1e1ca76328e2314a751078833a618620e8e66e4d',
  'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Medium/512-767.pbf': '985e56060887a8e774fdf62ec4619f26bd44d264fcb837d315023f87d768f8e2',
  'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Medium/64256-64511.pbf': '1bf32ff4dfc08579c5efe334bd618700fcf00a30018d0ae59d3053b4e7decaa1',
  'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Medium/65024-65279.pbf': 'f24c9ca288019e1aabe98bd48a2c480adfa379e6ef8b70da0c7f076a94570136',
  'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Medium/65280-65535.pbf': 'b97ca992c30adc2da836963c3ee7df4ac4492e794f277fb5fa1ed6ce4afdf3da',
  'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Medium/768-1023.pbf': '4b92939b4d3779b2d0b6be5b69c105e8c88352c047170e474011e82511ac03e9',
  'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Medium/8192-8447.pbf': 'cc38e4956207f0edba1aaf749b61e8f6f1678ef1ad443d32ee285b21d0eb67aa',
  'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Regular/0-255.pbf': '62c6d49b15fa836eb6aa45e259c7ca6762f44b011b09e47776efbe4a6db1b397',
  'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Regular/256-511.pbf': '2eca7561f9f566bcacfda5dd04fb5880baec1328ec0f5484678289a13994de8a',
  'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Regular/512-767.pbf': '6abc80badad0e823e228ab739515be257c8b33bc68bb077dd873030e9b2d143a',
  'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Regular/64256-64511.pbf': 'f4de4e219fb88e4856a6c278181d610761d39db843aef1461d1be11e0a391217',
  'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Regular/65024-65279.pbf': '79839b70b48fa9c4cae32f946571481c167adc35eae404044d1ca74514f731b1',
  'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Regular/65280-65535.pbf': '953b22dad634ed0eb0a4c80aeb8ee9f88a7f10d80a75fdc6e9265403f34d52a3',
  'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Regular/768-1023.pbf': '537ccbee79180f4f8b3f6d2bdd27df979260ce1a0358c40d7aa7db505d9b03aa',
  'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Regular/8192-8447.pbf': '8ea977a587352fe31b4159ffdbc9a40be79056f2472017c742ea1e4a931864b9',
  'https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.css': '576b085fdd9487a65a19215328c1e086c07ce5bf6da09b666b3806d3d008dae9',
  'https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.js': 'be9633c4d870e26fb37f1cfe5c5a77181667114003ea16207ac7850d8da8add1',
  'https://unpkg.com/pmtiles@3.2.1/dist/pmtiles.js': '367c19f8936d1d6c1b1820b0dee053f793fc29277655c3e471f5ed4d37b5f045',
}
export function catalog(arch = ARCH) {
  const x86 = arch === 'x86_64'
  const all = [
    { id: 'kiwix-tools', name: 'ZIM full-text search tool (kiwix-search, Xapian)', for: 'zim', kind: 'tar', bin: 'kiwix-search',
      urls: [x86 ? 'https://download.kiwix.org/release/kiwix-tools/kiwix-tools_linux-x86_64-musl-3.8.2.tar.gz' : 'https://download.kiwix.org/release/kiwix-tools/kiwix-tools_linux-aarch64-musl-3.8.2.tar.gz'] },
    { id: 'pmtiles', name: 'Offline map cutter (pmtiles)', for: 'maps', kind: 'tar', bin: 'pmtiles',
      urls: ['https://github.com/protomaps/go-pmtiles/releases/download/v1.31.2/go-pmtiles_1.31.2_Linux_' + (x86 ? 'x86_64' : 'arm64') + '.tar.gz'] },
    { id: 'map-viewer', name: 'Map viewer (MapLibre + PMTiles scripts)', for: 'maps', kind: 'files',
      urls: ['https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.js', 'https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.css', 'https://unpkg.com/pmtiles@3.2.1/dist/pmtiles.js'] },
    { id: 'sd-engine', name: 'Image engine (stable-diffusion.cpp, Vulkan GPU)', for: 'images', kind: 'zip', bin: 'sd-cli', unavailable: x86 ? '' : 'no ARM64 build is published yet',
      urls: ['https://github.com/leejet/stable-diffusion.cpp/releases/download/master-1239-786ac39/sd-master-786ac39-bin-Linux-Ubuntu-24.04-x86_64-vulkan.zip'] },
    { id: 'map-fonts', name: 'Map labels: fonts for place names and roads', for: 'maps', kind: 'fonts', urls: ['https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Regular/0-255.pbf', 'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Regular/256-511.pbf', 'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Regular/512-767.pbf', 'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Regular/768-1023.pbf', 'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Regular/8192-8447.pbf', 'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Regular/64256-64511.pbf', 'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Regular/65024-65279.pbf', 'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Regular/65280-65535.pbf', 'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Medium/0-255.pbf', 'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Medium/256-511.pbf', 'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Medium/512-767.pbf', 'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Medium/768-1023.pbf', 'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Medium/8192-8447.pbf', 'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Medium/64256-64511.pbf', 'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Medium/65024-65279.pbf', 'https://protomaps.github.io/basemaps-assets/fonts/Noto%20Sans%20Medium/65280-65535.pbf'] },
    { id: 'places', name: 'Town search list (GeoNames cities, worldwide)', for: 'maps', kind: 'ziptext', urls: ['https://download.geonames.org/export/dump/cities1000.zip'] },
    { id: 'sd-model', name: 'Image model: Stable Diffusion 1.5 (Q4_0 GGUF)', for: 'images', kind: 'file', file: 'sd-v1-5-q4_0.gguf',
      urls: ['https://huggingface.co/second-state/stable-diffusion-v1-5-GGUF/resolve/main/stable-diffusion-v1-5-pruned-emaonly-Q4_0.gguf'] },
    { id: 'cuda-engine', name: 'CUDA engine for NVIDIA GPUs (llama.cpp CUDA 12.8, used instead of Vulkan)', for: 'cuda', kind: 'tar', bin: 'llama-server',
      urls: ['https://github.com/ggml-org/llama.cpp/releases/download/' + CUDA_TAG + '/llama-' + CUDA_TAG + '-bin-ubuntu-cuda-12.8-x64.tar.gz', 'https://github.com/ggml-org/llama.cpp/releases/download/' + CUDA_TAG + '/cudart-llama-' + CUDA_TAG + '-bin-ubuntu-cuda-12.8-x64.tar.gz'] },
  ]
  return all.filter(a => !(a.for === 'images' && imagesHidden(arch)) && !(a.id === 'cuda-engine' && !nvidiaCudaOk(arch)))
}

export const jobs = new Map()   // id -> { id, got, total, done, error, cancelled }
const ctls = new Map()
export const addonDir = (base, id) => path.join(base, id)
export function freeBytes(dir) { try { fs.mkdirSync(dir, { recursive: true }); const s = fs.statfsSync(dir); return s.bavail * s.bsize } catch { return 0 } }
export function installed(base, id) { try { return JSON.parse(fs.readFileSync(path.join(addonDir(base, id), 'addon.json'), 'utf8')) } catch { return null } }
export function binPath(base, id) { const m = installed(base, id); return m && m.bin && fs.existsSync(m.bin) ? m.bin : '' }
export function fmtBytes(n) { return n >= 1e9 ? (n / 1e9).toFixed(2) + ' GB' : n >= 1e6 ? (n / 1e6).toFixed(1) + ' MB' : Math.round(n / 1e3) + ' KB' }

const sizeCache = new Map()
// Size before writing anything. Some servers (unpkg: the map viewer files) send no Content-Length; then the file is read once to count it.
export async function sizeOf(url, fetchImpl = fetch) {
  const real = fetchImpl === fetch
  if (real && sizeCache.has(url)) return sizeCache.get(url)
  let n = 0
  try { const r = await fetchImpl(url, { method: 'HEAD', redirect: 'follow', signal: AbortSignal.timeout(15000) }); n = Number(r.headers.get('content-length') || 0) } catch { n = 0 }
  if (!n) { try { const r = await fetchImpl(url, { method: 'GET', redirect: 'follow', headers: { 'accept-encoding': 'identity' }, signal: AbortSignal.timeout(60000) }); n = Number(r.headers.get('content-length') || 0); if (!n && r.body) for await (const c of r.body) n += c.length } catch { n = 0 } }
  if (n && real) sizeCache.set(url, n)
  return n
}
// Too big = needs more than 90% of the free space where it would go.
export function tooBig(total, free) { return total > 0 && free > 0 && total > free * 0.9 }

function findFile(dir, name, depth = 0) {
  if (depth > 5) return ''
  let ents = []; try { ents = fs.readdirSync(dir, { withFileTypes: true }) } catch { return '' }
  for (const e of ents) { const p = path.join(dir, e.name); if (e.isFile() && e.name === name) return p }
  for (const e of ents) if (e.isDirectory()) { const f = findFile(path.join(dir, e.name), name, depth + 1); if (f) return f }
  return ''
}

const queue = []        // 2.8.5 fix1: several selected add-ons download one after another
let pumping = false
export const queuedIds = () => queue.filter(q => !q.started).map(q => q.id)
export async function download(base, id, { fetchImpl = fetch, force = false, arch = ARCH } = {}) {
  const a = catalog(arch).find(x => x.id === id); if (!a) throw new Error('unknown add-on')
  if (a.unavailable) throw new Error(a.name + ': ' + a.unavailable)
  if (!base) throw new Error('pick a save folder first (AIME asks on first run); add-ons never go in the home folder by default')
  if (ctls.has(id)) throw new Error('already downloading')
  const dir = addonDir(base, id); const tmp = dir + '.part'; fs.rmSync(tmp, { recursive: true, force: true }); fs.mkdirSync(tmp, { recursive: true })
  const st = { id, name: a.name, got: 0, total: 0, done: false, error: '', cancelled: false }; jobs.set(id, st)
  const ctl = new AbortController(); ctls.set(id, ctl)
  try {
    for (const u of a.urls) st.total += await sizeOf(u, fetchImpl)
    const free = freeBytes(base)
    if (tooBig(st.total, free) && !force) throw new Error('too big: needs ' + fmtBytes(st.total) + ', only ' + fmtBytes(free) + ' free in ' + base)
    await transfer(a, st, ctl, tmp, dir, fetchImpl)
  } catch (e) { st.error = st.cancelled ? 'cancelled' : String(e.message || e); fs.rmSync(tmp, { recursive: true, force: true }) }
  finally { ctls.delete(id) }
  return st
}
async function transfer(a, st, ctl, tmp, dir, fetchImpl) {
    const id = st.id
    const files = []
    for (const u of a.urls) {
      const name = a.kind === 'file' && a.file ? a.file : a.kind === 'fonts' ? 'font-' + files.length + '.pbf' : decodeURIComponent(new URL(u).pathname.split('/').pop())
      if (!/^https:\/\//.test(u)) throw new Error('only HTTPS downloads are allowed: ' + name)
      const r = await fetchImpl(u, { redirect: 'follow', signal: ctl.signal }); if (!r.ok) throw new Error('HTTP ' + r.status + ' for ' + name)
      if (r.url && /^http:\/\//.test(r.url)) throw new Error('the download was redirected to plain HTTP: ' + name)
      const out = fs.createWriteStream(path.join(tmp, name)); const h = createHash('sha256')
      try { for await (const c of r.body) { if (st.cancelled) throw new Error('cancelled'); st.got += c.length; h.update(c); if (!out.write(c)) await new Promise(res => out.once('drain', res)) } }
      finally { await new Promise(res => out.end(res)) }
      const want = (a.sha256 && a.sha256[u]) || SHA256[u]; const got = h.digest('hex')
      if (want && fetchImpl === fetch && got !== want) throw new Error('checksum mismatch for ' + name + ' (download damaged or changed); nothing was installed')
      files.push(name)
    }
    if (st.cancelled) throw new Error('cancelled')
    if (a.kind === 'tar') for (const f of files) if (/\.tar\.(gz|xz)$/.test(f)) execFileSync('tar', ['-xf', f, '-C', '.'], { cwd: tmp, timeout: 300000 })
    if (a.kind === 'zip') execFileSync('python3', ['-c', 'import sys,zipfile; zipfile.ZipFile(sys.argv[1]).extractall(".")', files[0]], { cwd: tmp, timeout: 120000 })
    if (a.kind === 'tar' || a.kind === 'zip') for (const f of files) fs.rmSync(path.join(tmp, f), { force: true })
    if (a.kind === 'fonts') { for (let i = 0; i < a.urls.length; i++) { const u = new URL(a.urls[i]).pathname.split('/'); const stack = decodeURIComponent(u[u.length - 2]); const d = path.join(tmp, 'fonts', stack); fs.mkdirSync(d, { recursive: true }); fs.renameSync(path.join(tmp, files[i]), path.join(d, decodeURIComponent(u[u.length - 1]))) } }
    if (a.kind === 'ziptext') { execFileSync('python3', ['-c', 'import sys,zipfile; zipfile.ZipFile(sys.argv[1]).extractall(".")', files[0]], { cwd: tmp, timeout: 120000 }); fs.rmSync(path.join(tmp, files[0]), { force: true }) }
    fs.rmSync(dir, { recursive: true, force: true }); fs.renameSync(tmp, dir)
    let bin = ''
    if (a.bin) { bin = findFile(dir, a.bin); if (!bin) throw new Error(a.bin + ' was not in the download'); fs.chmodSync(bin, 0o755); if (a.id === 'sd-engine') for (const f of fs.readdirSync(path.dirname(bin))) if (/\.so/.test(f)) try { fs.chmodSync(path.join(path.dirname(bin), f), 0o755) } catch {} }
    const file = a.kind === 'file' ? path.join(dir, files[0]) : ''
    fs.writeFileSync(path.join(dir, 'addon.json'), JSON.stringify({ id, name: a.name, bin, file, files, bytes: st.got, when: new Date().toISOString() }, null, 1))
    st.done = true
}
// Plan several add-ons: sizes, total, free space, and whether the total is too big.
export async function planMany(base, ids, { fetchImpl = fetch, arch = ARCH } = {}) {
  const cat = catalog(arch); const items = []
  for (const id of [...new Set(ids.map(String))]) { const a = cat.find(x => x.id === id); if (!a) continue; let size = 0; if (!a.unavailable) for (const u of a.urls) size += await sizeOf(u, fetchImpl); items.push({ id, name: a.name, size, unavailable: a.unavailable || '' }) }
  const total = items.filter(x => !x.unavailable).reduce((t, x) => t + x.size, 0); const free = base ? freeBytes(base) : 0
  return { items, total, free, tooBig: tooBig(total, free) }
}
// Queue several: each gets a job (so progress and Cancel work per add-on); they run one after another.
export function enqueueMany(base, ids, { fetchImpl = fetch, force = false, arch = ARCH } = {}) {
  const cat = catalog(arch); const added = []
  for (const id of [...new Set(ids.map(String))]) {
    const a = cat.find(x => x.id === id); if (!a || a.unavailable || ctls.has(id) || queue.some(q => q.id === id)) continue
    const st = { id, name: a.name, got: 0, total: 0, done: false, error: '', cancelled: false, queued: true }; jobs.set(id, st)
    queue.push({ id, st, base, fetchImpl, force, arch, started: false }); added.push(id)
  }
  pump(); return added
}
async function pump() {
  if (pumping) return; pumping = true
  try {
    while (queue.length) {
      const q = queue[0]; q.started = true
      if (q.st.cancelled) { q.st.error = 'cancelled'; q.st.queued = false; queue.shift(); continue }
      const a = catalog(q.arch).find(x => x.id === q.id); const st = q.st; st.queued = false
      const dir = addonDir(q.base, q.id); const tmp = dir + '.part'; const ctl = new AbortController(); ctls.set(q.id, ctl)
      try { fs.rmSync(tmp, { recursive: true, force: true }); fs.mkdirSync(tmp, { recursive: true }); for (const u of a.urls) st.total += await sizeOf(u, q.fetchImpl); await transfer(a, st, ctl, tmp, dir, q.fetchImpl) }
      catch (e) { st.error = st.cancelled ? 'cancelled' : String(e.message || e); fs.rmSync(tmp, { recursive: true, force: true }) }
      finally { ctls.delete(q.id); queue.shift() }
    }
  } finally { pumping = false }
}
export function cancel(id) { const c = ctls.get(id); const st = jobs.get(id); if (c && st) { st.cancelled = true; try { c.abort() } catch {} return true }
  const q = queue.find(x => x.id === id && !x.started); if (q) { q.st.cancelled = true; q.st.queued = false; q.st.error = 'cancelled'; queue.splice(queue.indexOf(q), 1); return true }   // waiting in line
  return false }
// Cancel every download that is running or waiting in line.
export function cancelAll() { const ids = [...ctls.keys(), ...queuedIds()]; let n = 0; for (const id of ids) if (cancel(id)) n++; return n }
export function remove(base, id) { if (!base || !catalog().some(x => x.id === id)) return false; fs.rmSync(addonDir(base, id), { recursive: true, force: true }); return true }
export async function list(base, { fetchImpl = fetch, sizes = true } = {}) {
  const cat = catalog()
  const out = []
  for (const a of cat) {
    const m = base ? installed(base, a.id) : null
    let total = 0; if (sizes && !m && !a.unavailable) for (const u of a.urls) total += await sizeOf(u, fetchImpl)
    out.push({ id: a.id, name: a.name, for: a.for, size: m ? m.bytes : total, installed: !!m, unavailable: a.unavailable || '', job: jobs.get(a.id) || null, queued: queuedIds().includes(a.id) })
  }
  return { folder: base || '', free: base ? freeBytes(base) : 0, addons: out, arch: ARCH, home: os.homedir(), images: !imagesHidden(), cuda: nvidiaCudaOk() }
}
