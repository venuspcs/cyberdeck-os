// Manual LAN peers on the one TLS port. No multicast. The pairing key is never sent to a host.
import { peerAllowlist, peerAllowed } from './guard.mjs'
import { peerFetch, peerFailureKind } from './peerlink.mjs'
import os from 'node:os'

export const loadAvg = () => (os.loadavg()[0] / Math.max(1, os.cpus().length))

export function hostOf(url) {
  try { return new URL(url).hostname } catch { return '' }
}

export function sameNameWarning(name) {
  return `Both machines are named ${name}. Rename one in Settings.`
}

export function movePrompt(name, ip) {
  return `${name} moved to ${ip}. Update?`
}

export function statusForSaved(url, outcome, lockouts = []) {
  const ip = hostOf(url)
  if ((lockouts || []).some(row => row && row.ip === ip)) return { status: 'locked', label: 'Locked out' }
  if (outcome?.status === 'mismatch') return { status: 'mismatch', label: 'Code mismatch' }
  if (outcome?.status === 'connected') return { status: 'connected', label: 'Connected' }
  return { status: 'unreachable', label: 'Not answering' }
}

// A probe or a discovery packet. Same-name peers stay visible as a warning.
// A known name at a new address is offered to the user. Nothing is rewritten here.
export function judgeProbe({ nodeName, names, url, info, errorKind }) {
  if (errorKind === 'mismatch') return { status: 'mismatch', label: 'Code mismatch', keep: false }
  if (errorKind || !info?.name) return { status: 'unreachable', label: 'Not answering', keep: false }
  const name = String(info.name)
  if (name === nodeName) {
    return {
      status: 'connected', label: 'Connected', keep: false,
      sameName: { name, url, warning: sameNameWarning(name) }
    }
  }
  let move = null
  for (const [savedUrl, savedName] of Object.entries(names || {})) {
    if (savedName !== name || hostOf(savedUrl) === hostOf(url)) continue
    const ip = hostOf(url)
    move = { name, from: savedUrl, to: url, ip, prompt: movePrompt(name, ip) }
    break
  }
  return { status: 'connected', label: 'Connected', keep: true, name, move }
}

export class Peers {
  constructor(cfg) { this.cfg = cfg; this.map = new Map(); this.outcomes = new Map(); this.moves = new Map(); this.sameName = null }
  list(now = Date.now()) {
    for (const [origin, p] of [...this.map]) if (!p || now - p.seen >= 30000) this.map.delete(origin)
    return [...this.map.values()].filter(p => p.verified && peerAllowed(this.cfg, p.url))
  }
  get(name) {
    const hits = this.list().filter(p => p.name === name)
    return hits.length === 1 ? hits[0] : undefined
  }
  outcome(url) { return this.outcomes.get(url) || null }
  noteIdentity(name, url) {
    const judged = judgeProbe({
      nodeName: this.cfg.nodeName, names: this.cfg.peers?.names || {}, url, info: name ? { name } : null
    })
    this._keepJudgement(url, judged)
  }
  _keepJudgement(origin, judged) {
    this.outcomes.set(origin, { status: judged.status, label: judged.label, name: judged.name || judged.sameName?.name || '' })
    if (judged.sameName) this.sameName = judged.sameName
    else if (this.sameName?.url === origin) this.sameName = null
    if (judged.move) this.moves.set(`${judged.move.name}|${judged.move.to}`, judged.move)
  }
  moveList() {
    const names = this.cfg.peers?.names || {}
    for (const [key, move] of [...this.moves]) {
      const stale = !Object.entries(names).some(([url, name]) => name === move.name && hostOf(url) !== hostOf(move.to))
      if (stale) this.moves.delete(key)
    }
    return [...this.moves.values()]
  }
  async probe(url) {
    let origin
    try { origin = new URL(url); origin = `${origin.protocol}//${origin.hostname}:${origin.port}` } catch { return }
    if (!peerAllowed(this.cfg, origin) || !this.cfg.apiKey) return
    let info = null
    let errorKind = ''
    try {
      const r = await peerFetch(this.cfg, origin + '/api/peer/info', { timeout: 3000 })
      if (!r.ok) errorKind = 'unreachable'
      else info = await r.json()
    } catch (e) { errorKind = peerFailureKind(e) }
    const judged = judgeProbe({
      nodeName: this.cfg.nodeName, names: this.cfg.peers?.names || {}, url: origin, info, errorKind
    })
    this.recordProbe(origin, judged, info)
  }
  // One missed probe keeps the last good sighting for 30 seconds.
  // A code mismatch or the same machine name drops it at once.
  recordProbe(origin, judged, info) {
    this._keepJudgement(origin, judged)
    if (!judged.keep) {
      if (judged.status === 'mismatch' || judged.sameName) this.map.delete(origin)
      return
    }
    if (!info?.name) return
    for (const p of this.map.values()) if (p.url !== origin && p.name === info.name && Date.now() - p.seen < 30000) return
    this.map.set(origin, {
      name: info.name, url: origin, models: Array.isArray(info.models) ? info.models : [],
      busy: Number(info.busy) || 0, load: Number(info.load) || 0, ramAvailGB: info.ramAvailGB, vramFreeGB: info.vramFreeGB,
      gttFreeGB: info.gttFreeGB, gpuKind: info.gpuKind || 'none', swap: info.swap || null,
      cpuThreads: Number(info.cpuThreads) || 0, tokensPerSec: Number(info.tokensPerSec) || 0,
      hardware: info.hardware || null, limits: info.hardware?.limits || null,
      gpuModel: info.hardware?.gpus?.[0]?.model || '', powerLimitW: info.hardware?.gpus?.[0]?.powerLimitW || 0,
      cpuTempC: info.hardware?.temps?.cpuC || 0, gpuTempC: info.hardware?.temps?.gpuC || 0,
      vramTotalGB: info.hardware?.gpus?.[0]?.vramTotalGB || info.vramTotalGB,
      reclaimGB: info.reclaimGB, defaultProvider: info.defaultProvider || 'ollama', seen: Date.now(), verified: true,
      version: info.version || '', arch: info.arch || '', roles: Array.isArray(info.roles) ? info.roles.filter(r => typeof r === 'string').slice(0, 12) : [], remoteJobs: info.remoteJobs === true   // 2.7.0: role dispatch
    })
  }
  start() {
    const tick = () => { for (const u of peerAllowlist(this.cfg)) this.probe(u) }
    tick(); this.timer = setInterval(tick, 5000)
  }
  stop() { clearInterval(this.timer) }
}
