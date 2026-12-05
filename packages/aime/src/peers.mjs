// Manual LAN peers on the one TLS port. No multicast. The pairing key is never sent to a host.
import { peerAllowlist, peerAllowed } from './guard.mjs'
import { peerFetch } from './peerlink.mjs'
import os from 'node:os'

export class Peers {
  constructor(cfg) { this.cfg = cfg; this.map = new Map() }
  list() {
    const now = Date.now()
    return [...this.map.values()].filter(p => p.verified && now - p.seen < 30000 && peerAllowed(this.cfg, p.url))
  }
  get(name) {
    const hits = this.list().filter(p => p.name === name)
    return hits.length === 1 ? hits[0] : undefined
  }
  async probe(url) {
    let origin
    try { origin = new URL(url); origin = `${origin.protocol}//${origin.hostname}:${origin.port}` } catch { return }
    if (!peerAllowed(this.cfg, origin) || !this.cfg.apiKey) return
    try {
      const r = await peerFetch(this.cfg, origin + '/api/peer/info', { timeout: 3000 })
      if (!r.ok) return
      const info = await r.json()
      if (!info?.name || info.name === this.cfg.nodeName) return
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
        reclaimGB: info.reclaimGB, defaultProvider: info.defaultProvider || 'ollama', seen: Date.now(), verified: true
      })
    } catch { /* offline or not paired */ }
  }
  start() {
    const tick = () => { for (const u of peerAllowlist(this.cfg)) this.probe(u) }
    tick(); this.timer = setInterval(tick, 5000)
  }
  stop() { clearInterval(this.timer) }
}

export const loadAvg = () => (os.loadavg()[0] / Math.max(1, os.cpus().length))
