// LAN peering: UDP multicast beacons for auto-discovery + static peer URLs (other subnets / VPN).
// Each peer exposes GET /api/peer/info { name, url, models, busy, load } over HTTP.
import dgram from 'node:dgram'; import os from 'node:os'

export class Peers {
  constructor(cfg, selfInfo) { this.cfg = cfg; this.selfInfo = selfInfo; this.map = new Map() }
  list() { const now = Date.now(); return [...this.map.values()].filter(p => now - p.seen < 30000) }
  get(name) { return this.list().find(p => p.name === name) }

  async probe(url) {
    try {
      const h = this.cfg.apiKey ? { authorization: `Bearer ${this.cfg.apiKey}` } : {}
      const r = await fetch(url + '/api/peer/info', { headers: h, signal: AbortSignal.timeout(3000) })
      const info = await r.json(); if (info.name === this.cfg.nodeName) return
      this.map.set(info.name, { ...info, url, apiKey: this.cfg.apiKey, seen: Date.now() })
    } catch { /* offline */ }
  }

  start() {
    const { discovery, multicast, port } = this.cfg.peers
    const tick = () => this.cfg.peers.static.forEach(u => this.probe(u.replace(/\/$/, '')))
    tick(); this.staticTimer = setInterval(tick, 10000)
    if (!discovery) return
    const sock = this.sock = dgram.createSocket({ type: 'udp4', reuseAddr: true })
    sock.on('message', (msg, rinfo) => {
      try { const b = JSON.parse(msg); if (b.aime !== 1 || b.name === this.cfg.nodeName) return
        this.probe(`http://${rinfo.address}:${b.port}`) } catch {}
    })
    sock.on('error', e => console.error('[peers] discovery disabled:', e.message))
    sock.bind(port, () => {
      try { sock.addMembership(multicast); sock.setMulticastTTL(1) } catch (e) { console.error('[peers]', e.message) }
      const beacon = () => sock.send(JSON.stringify({ aime: 1, name: this.cfg.nodeName, port: this.cfg.listen.port }), port, multicast)
      beacon(); this.beaconTimer = setInterval(beacon, 5000)
    })
  }
  stop() { clearInterval(this.staticTimer); clearInterval(this.beaconTimer); this.sock?.close() }
}

export const loadAvg = () => (os.loadavg()[0] / os.cpus().length)
