// AIME 2.8.5: security check (your own gear only), ZIM full-text search, offline maps, local images, browser agent steps.
import fs from 'node:fs'; import path from 'node:path'; import net from 'node:net'; import { spawn } from 'node:child_process'

// ---------------- Security check: defensive, this computer and its own LAN only
export const RISKY = { 21: 'FTP (sends passwords in plain text)', 23: 'Telnet (plain text)', 139: 'Windows file sharing (old SMB)', 445: 'Windows/Samba file sharing', 3389: 'Remote Desktop', 5900: 'VNC remote screen', 6379: 'Redis database (often no password)', 27017: 'MongoDB (often no password)', 11434: 'Ollama AI API (anyone on the network can use your models)', 8080: 'web admin/proxy', 2375: 'Docker API without TLS (full control of the machine)' }
export const LAN_PORTS = [21, 22, 23, 53, 80, 139, 443, 445, 554, 1883, 2375, 3389, 5900, 6379, 8080, 8443, 11434, 27017]
export function parseSs(text) {
  const out = []
  for (const l of String(text || '').split('\n')) {
    const f = l.trim().split(/\s+/); if (f.length < 5) continue
    const proto = f[0]; const local = f[4]; const m = local.match(/^(.*):(\d+)$/); if (!m) continue
    const addr = m[1].replace(/^\[|\]$/g, '').replace(/%.*$/, ''); const port = +m[2]
    out.push({ proto, addr, port, everyone: addr === '*' || addr === '0.0.0.0' || addr === '::' })
  }
  return out
}
export function auditSshd(text) {
  const notes = []; const t = String(text || '')
  const get = k => { const m = t.match(new RegExp('^\\s*' + k + '\\s+(\\S+)', 'mi')); return m ? m[1].toLowerCase() : '' }
  if (!t) return notes
  if (get('PermitRootLogin') === 'yes') notes.push({ level: 'warn', text: 'SSH lets root log in with a password (PermitRootLogin yes). Set it to no or prohibit-password.' })
  if (get('PasswordAuthentication') !== 'no') notes.push({ level: 'info', text: 'SSH accepts passwords. Keys only (PasswordAuthentication no) is safer if you use SSH.' })
  if (get('PermitEmptyPasswords') === 'yes') notes.push({ level: 'bad', text: 'SSH allows empty passwords. Turn PermitEmptyPasswords off.' })
  return notes
}
export function privateCidr(c) {
  const m = String(c).match(/^(\d+)\.(\d+)\.(\d+)\.(\d+)\/(\d+)$/); if (!m) return false
  const [a, b] = [+m[1], +m[2]]
  return a === 10 || (a === 172 && b >= 16 && b <= 31) || (a === 192 && b === 168)
}
// Hosts of the /24 that holds this computer (bigger LANs are cut to the own /24 so a scan stays small and local).
export function hostsOf(cidr) {
  if (!privateCidr(cidr)) throw new Error('only private home/office networks can be scanned (10.x, 172.16-31.x, 192.168.x)')
  const [ip] = cidr.split('/'); const p = ip.split('.').map(Number); const out = []
  for (let i = 1; i < 255; i++) out.push(p[0] + '.' + p[1] + '.' + p[2] + '.' + i)
  return out
}
export function tcpOpen(host, port, timeout = 350) { return new Promise(ok => { const s = net.connect({ host, port }); let done = false; const fin = v => { if (done) return; done = true; s.destroy(); ok(v) }; s.setTimeout(timeout, () => fin(false)); s.once('connect', () => fin(true)); s.once('error', () => fin(false)) }) }
export async function lanScan(cidr, { ports = LAN_PORTS, probe = tcpOpen, signal = null, onStep = () => {}, width = 128 } = {}) {
  const hosts = hostsOf(cidr); const tasks = []; for (const h of hosts) for (const p of ports) tasks.push([h, p])
  const found = new Map(); let i = 0, n = 0
  const worker = async () => { while (i < tasks.length) { if (signal && signal.aborted) throw new Error('cancelled'); const [h, p] = tasks[i++]; if (await probe(h, p)) { if (!found.has(h)) found.set(h, []); found.get(h).push(p) } if (++n % 500 === 0) onStep('Scanning ' + cidr + ': ' + Math.round(100 * n / tasks.length) + '%…') } }
  await Promise.all(Array.from({ length: Math.min(width, tasks.length) }, worker))
  return [...found].map(([host, open]) => ({ host, open: open.sort((a, b) => a - b), risky: open.filter(p => RISKY[p]).map(p => p + ' ' + RISKY[p]) })).sort((a, b) => +a.host.split('.')[3] - +b.host.split('.')[3])
}
export async function securityCheck({ hostRun, ufwState, lanSubnets, lan = false, signal = null, onStep = () => {}, probe } = {}) {
  const r = { when: new Date().toISOString(), scope: 'this computer' + (lan ? ' and its own local network' : ''), findings: [], listening: [], firewall: 'unknown', lan: [] }
  onStep('Listing open ports on this computer…')
  const ss = hostRun('ss', ['-tulnH']); r.listening = ss.ok ? parseSs(ss.out) : []
  if (!ss.ok) r.findings.push({ level: 'info', text: 'Could not list open ports (ss is missing on the host).' })
  for (const l of r.listening) if (l.everyone && RISKY[l.port]) r.findings.push({ level: 'warn', text: 'Port ' + l.port + ' (' + RISKY[l.port] + ') is open to every computer on the network.' })
  onStep('Checking the firewall…'); r.firewall = ufwState()
  if (r.firewall === 'inactive') r.findings.push({ level: 'warn', text: 'The firewall (ufw) is installed but off.' })
  onStep('Checking SSH settings…'); const sc = hostRun('cat', ['/etc/ssh/sshd_config']); if (sc.ok) r.findings.push(...auditSshd(sc.out))
  if (lan) { for (const c of lanSubnets()) { if (signal && signal.aborted) throw new Error('cancelled'); onStep('Scanning your network ' + c + '…'); r.lan.push(...await lanScan(c, { signal, onStep, probe })) }
    for (const h of r.lan) for (const x of h.risky) r.findings.push({ level: 'warn', text: h.host + ' has ' + x + ' open on your network.' }) }
  if (!r.findings.length) r.findings.push({ level: 'ok', text: 'Nothing risky found.' })
  return r
}

// ---------------- ZIM full-text (Xapian) through the downloaded kiwix-search
export function parseKiwixSearch(text, max = 30) { return String(text || '').split('\n').map(s => s.trim()).filter(s => s && !/^(warning|error|usage)/i.test(s)).slice(0, max) }
export function run(bin, args, { signal = null, timeout = 60000, cwd, env } = {}) {
  return new Promise((ok, bad) => {
    const p = spawn(bin, args, { cwd, env: env ? { ...process.env, ...env } : process.env, stdio: ['ignore', 'pipe', 'pipe'] }); let out = '', err = ''
    const kill = () => { try { p.kill('SIGTERM') } catch {} }
    const t = setTimeout(kill, timeout); signal && signal.addEventListener('abort', kill, { once: true })
    p.stdout.on('data', d => { out += d; if (out.length > 4e6) out = out.slice(-2e6) }); p.stderr.on('data', d => { err += d; if (err.length > 2e5) err = err.slice(-1e5) })
    p.on('error', e => { clearTimeout(t); bad(e) })
    p.on('close', code => { clearTimeout(t); if (signal && signal.aborted) return bad(new Error('cancelled')); code === 0 ? ok({ out, err }) : bad(new Error((err || out).trim().split('\n').slice(-2).join(' ') || 'exit ' + code)) })
  })
}
export async function zimFulltext(bin, zims, q, { runner = run, max = 30, signal = null, onStep = () => {} } = {}) {
  const results = []
  let i = 0
  for (const z of zims) { if (signal && signal.aborted) throw new Error('cancelled'); onStep('Searching inside ZIM ' + (++i) + ' of ' + zims.length + ': ' + String(z).split('/').pop() + '…'); try { const { out } = await runner(bin, [z, q], { timeout: 60000, signal }); for (const p of parseKiwixSearch(out, max)) results.push({ file: z, path: p }) } catch (e) { if (signal && signal.aborted) throw new Error('cancelled'); results.push({ file: z, error: String(e.message || e) }) } }
  return results
}

// ---------------- Offline maps: cut a region out of the Protomaps world map (HTTP range reads), view it offline
export const REGIONS = [
  { id: 'baldwin-al', name: 'Baldwin County, Alabama', bbox: [-88.04, 30.22, -87.36, 31.32], maxzoom: 15 },
  { id: 'alabama', name: 'Alabama', bbox: [-88.48, 30.14, -84.88, 35.01], maxzoom: 13 },
  { id: 'gulf-coast', name: 'Gulf Coast (Houston to Tampa)', bbox: [-95.6, 27.6, -82.3, 31.6], maxzoom: 12 },
  { id: 'usa', name: 'United States (overview)', bbox: [-125, 24.4, -66.9, 49.4], maxzoom: 8 },
]
export function okBbox(b) { return Array.isArray(b) && b.length === 4 && b.every(Number.isFinite) && b[0] >= -180 && b[2] <= 180 && b[1] >= -90 && b[3] <= 90 && b[0] < b[2] && b[1] < b[3] }
export async function latestPlanet(fetchImpl = fetch) {
  const r = await fetchImpl('https://build-metadata.protomaps.dev/builds.json', { signal: AbortSignal.timeout(15000) }); const j = await r.json()
  const k = j.filter(x => /^\d{8}\.pmtiles$/.test(x.key)).map(x => x.key).sort().pop(); if (!k) throw new Error('no world map build listed')
  return 'https://build.protomaps.com/' + k
}
export function parseDryRun(text) { const m = String(text).match(/archive size of ([\d.]+)\s*([KMGT]?B)/i) || String(text).match(/total size[^\d]*([\d.]+)\s*([KMGT]?B)/i); if (!m) return 0; const mul = { B: 1, KB: 1e3, MB: 1e6, GB: 1e9, TB: 1e12 }[m[2].toUpperCase()] || 1; return Math.round(+m[1] * mul) }
export const safeName = s => String(s || '').toLowerCase().replace(/[^a-z0-9-]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 60)
export function viewerHtml(name, { fonts = false } = {}) {
  const labels = fonts ? "," + [
    { id: 'roadname', type: 'symbol', source: 'm', 'source-layer': 'roads', minzoom: 12, layout: { 'symbol-placement': 'line', 'text-field': ['coalesce', ['get', 'name:en'], ['get', 'name']], 'text-font': ['Noto Sans Regular'], 'text-size': 11 }, paint: { 'text-color': '#4a4a4a', 'text-halo-color': '#ffffff', 'text-halo-width': 1.2 } },
    { id: 'watername', type: 'symbol', source: 'm', 'source-layer': 'water', filter: ['has', 'name'], layout: { 'text-field': ['coalesce', ['get', 'name:en'], ['get', 'name']], 'text-font': ['Noto Sans Regular'], 'text-size': 12 }, paint: { 'text-color': '#2d5f8a', 'text-halo-color': '#ffffff', 'text-halo-width': 1 } },
    { id: 'places', type: 'symbol', source: 'm', 'source-layer': 'places', filter: ['in', ['get', 'kind'], ['literal', ['country', 'region', 'locality']]], layout: { 'text-field': ['coalesce', ['get', 'name:en'], ['get', 'name']], 'text-font': ['Noto Sans Medium'], 'text-size': ['interpolate', ['linear'], ['zoom'], 4, 11, 12, 16] }, paint: { 'text-color': '#222222', 'text-halo-color': '#ffffff', 'text-halo-width': 1.5 } },
  ].map(x => JSON.stringify(x)).join(",") : ""
  return '<!doctype html><html><head><meta charset="utf-8"><title>AIME Maps: ' + name + '</title><link rel="stylesheet" href="/maps/lib/maplibre-gl.css"><script src="/maps/lib/maplibre-gl.js"><\/script><script src="/maps/lib/pmtiles.js"><\/script>' +
  '<style>html,body,#m{margin:0;height:100%;background:#0b1115}#bar{position:absolute;top:8px;left:8px;z-index:5;background:rgba(255,255,255,.94);padding:6px;border-radius:6px;font:13px sans-serif;max-width:420px}#bar input{width:170px}#res div{cursor:pointer;padding:2px 4px}#res div:hover{background:#e6eef7}#gps{margin-left:6px;color:#333}.here{width:16px;height:16px;border-radius:50%;background:#1e6fff;border:3px solid #fff;box-shadow:0 0 6px #0008}</style></head><body><div id="m"></div>' +
  '<div id="bar"><input id="q" placeholder="Find a town…"><button id="go">Search</button><button id="gpsb" hidden>📍 GPS</button><span id="gps"></span>' + (fonts ? '' : '<div style="color:#7a4b00">Place names and road names need the "Map labels" add-on (Hardware tab > Extras).</div>') + '<div id="res"></div></div>' +
  '<script>' +
  'const NAME=' + JSON.stringify(String(name)) + ';' +
  'const p=new pmtiles.Protocol();maplibregl.addProtocol("pmtiles",p.tile);const u="pmtiles://"+location.origin+"/maps/file/"+NAME+".pmtiles";' +
  'const L=(id,type,src,color,extra)=>Object.assign({id,type,source:"m","source-layer":src,paint:type=="fill"?{"fill-color":color}:{"line-color":color,"line-width":extra||1}},{});' +
  'const map=new maplibregl.Map({container:"m",style:{version:8,' + (fonts ? 'glyphs:"/maps/fonts/{fontstack}/{range}.pbf",' : '') + 'sources:{m:{type:"vector",url:u}},layers:[{id:"bg",type:"background",paint:{"background-color":"#f2efe9"}},L("earth","fill","earth","#f2efe9"),L("landuse","fill","landuse","#dfe8d4"),L("water","fill","water","#a9cbe6"),L("bld","fill","buildings","#d9d0c9"),L("roads","line","roads","#ffffff",1.5),L("rail","line","transit","#999",1),L("bnd","line","boundaries","#9a7fa6",1)' + labels + ']}});' +
  'map.addControl(new maplibregl.NavigationControl());map.addControl(new maplibregl.ScaleControl());let B=null;Promise.resolve().then(()=>p.get(u.replace("pmtiles://",""))).then(t=>t&&t.getHeader?t.getHeader():null).then(h=>{B=[h.minLon,h.minLat,h.maxLon,h.maxLat];map.fitBounds(B,{animate:false})}).catch(()=>{});' +
  'let mark=null;function pin(lon,lat,label,cls){if(mark)mark.remove();const el=cls?Object.assign(document.createElement("div"),{className:cls}):undefined;mark=new maplibregl.Marker(el?{element:el}:{}).setLngLat([lon,lat]).setPopup(new maplibregl.Popup().setText(label)).addTo(map);map.flyTo({center:[lon,lat],zoom:Math.max(map.getZoom(),12)})}' +
  'async function search(){const q=document.getElementById("q").value.trim();const res=document.getElementById("res");if(!q){res.innerHTML="";return}res.textContent="Searching…";' +
  'try{const r=await (await fetch("/maps/places?q="+encodeURIComponent(q)+"&map="+encodeURIComponent(NAME))).json();if(r.error){res.textContent=r.error;return}res.innerHTML="";if(!r.results.length){res.textContent="No town found.";return}' +
  'for(const x of r.results){const d=document.createElement("div");d.textContent=x.name+(x.admin?", "+x.admin:"")+(x.country?", "+x.country:"")+(x.inMap?"":" (outside this map)");d.onclick=()=>{pin(x.lon,x.lat,x.name);res.innerHTML=""};res.appendChild(d)}}catch(e){res.textContent="Search failed: "+e}}' +
  'document.getElementById("go").onclick=search;document.getElementById("q").addEventListener("keydown",e=>{if(e.key==="Enter")search()});' +
  'let gpsTimer=null,here=null;async function gps(){const out=document.getElementById("gps");try{const g=await (await fetch("/maps/gps")).json();' +
  'if(!g.found){out.textContent=g.message||"No GPS found";return}if(g.fix===false){out.textContent=g.message;return}' +
  'out.textContent="GPS "+g.lat.toFixed(5)+", "+g.lon.toFixed(5)+" ("+g.source+")";if(here)here.remove();const el=document.createElement("div");el.className="here";here=new maplibregl.Marker({element:el}).setLngLat([g.lon,g.lat]).setPopup(new maplibregl.Popup().setText("You are here")).addTo(map);' +
  'if(!gpsTimer){map.flyTo({center:[g.lon,g.lat],zoom:Math.max(map.getZoom(),13)});gpsTimer=setInterval(gps,5000)}}catch(e){out.textContent="GPS: "+e}}' +
  // 2.8.9: GPS button only when a GPS device exists
  'fetch("/maps/gps").then(r=>r.json()).then(g=>{document.getElementById("gpsb").hidden=!(g&&g.found)}).catch(()=>{});' +
  'document.getElementById("gpsb").onclick=()=>{if(gpsTimer){clearInterval(gpsTimer);gpsTimer=null;if(here){here.remove();here=null}document.getElementById("gps").textContent="";return}gps()};' +
  '<\/script></body></html>'
}

// ---------------- Local images (stable-diffusion.cpp)
// 2.8.9: SD 1.5 defaults that keep detail: 30 steps, CFG 7.5, DPM++ 2M with the Karras schedule, and a negative prompt.
export const SD_NEGATIVE = 'blurry, smeared, flat, low quality, lowres, deformed, distorted, watermark, text, cartoon, painting'
export function sdArgs(model, prompt, out, { steps = 30, w = 512, h = 512, seed = -1, negative = SD_NEGATIVE } = {}) { return ['-m', model, '-p', String(prompt).slice(0, 1000), '-n', String(negative), '-o', out, '--steps', String(Math.max(1, Math.min(50, steps | 0))), '--cfg-scale', '7.5', '--sampling-method', 'dpm++2m', '--scheduler', 'karras', '-W', String(w), '-H', String(h), '--seed', String(seed)] }

// ---------------- Browser agent: one step at a time, the person approves each one in the GUI
export const BROWSER_SYSTEM = 'You control a web browser for the person, one action at a time. You get the goal, the page (URL, title, visible text) and numbered clickable/typeable elements. Reply with ONLY one JSON object, one of: {"do":"open","url":"https://..."} {"do":"click","n":3} {"do":"type","n":5,"text":"...","enter":true} {"do":"scroll"} {"do":"back"} {"do":"done","answer":"what you found, in plain words"}. Never type passwords, card numbers or personal details; if a login or payment is needed, reply done and say so.'
export function parseAction(text) {
  const m = String(text || '').match(/\{[\s\S]*\}/); if (!m) return { do: 'done', answer: String(text || '').trim().slice(0, 2000) || 'No action.' }
  let a; try { a = JSON.parse(m[0]) } catch { return { do: 'done', answer: 'The model gave an unreadable action.' } }
  const d = String(a.do || a.action || '').toLowerCase()
  if (d === 'open') { const u = String(a.url || ''); return /^https?:\/\//i.test(u) ? { do: 'open', url: u } : { do: 'done', answer: 'Refused to open a non-web address.' } }
  if (d === 'click') return Number.isInteger(+a.n) ? { do: 'click', n: +a.n } : { do: 'done', answer: 'Bad click.' }
  if (d === 'type') return Number.isInteger(+a.n) ? { do: 'type', n: +a.n, text: String(a.text || '').slice(0, 500), enter: !!a.enter } : { do: 'done', answer: 'Bad type.' }
  if (d === 'scroll' || d === 'back') return { do: d }
  return { do: 'done', answer: String(a.answer || a.text || 'Done.').slice(0, 4000) }
}
export function browserMessages(goal, page, history = []) {
  const els = (page.elements || []).slice(0, 80).map(e => '[' + e.n + '] ' + e.tag + (e.type ? '(' + e.type + ')' : '') + ' ' + String(e.text || '').slice(0, 80)).join('\n')
  return [{ role: 'system', content: BROWSER_SYSTEM }, { role: 'user', content: 'Goal: ' + String(goal).slice(0, 1000) + '\n\nSteps so far:\n' + (history.slice(-8).map((h, i) => (i + 1) + '. ' + JSON.stringify(h)).join('\n') || '(none)') + '\n\nURL: ' + (page.url || '') + '\nTitle: ' + (page.title || '') + '\n\nElements:\n' + (els || '(none)') + '\n\nPage text:\n' + String(page.text || '').slice(0, 5000) }]
}
