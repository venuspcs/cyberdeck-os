// AIME 2.8.3: LAN web chat survives an AIME restart (on state + PIN), and recovers when the old copy still holds the port
import assert from 'node:assert/strict'
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import http from 'node:http'
import * as A from '../src/aime28.mjs'
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'aime283lan-')); const port = 19100 + Math.floor(Math.random() * 400); const PIN = '4' + '83920'
const chat = async m => 'echo: ' + m[m.length - 1].content
const post = (p, body, tok) => new Promise((ok, bad) => { const r = http.request({ host: '127.0.0.1', port, path: p, method: 'POST', headers: { 'content-type': 'application/json', ...(tok ? { authorization: 'Bearer ' + tok } : {}) } }, res => { let b = ''; res.on('data', d => b += d); res.on('end', () => ok({ code: res.statusCode, body: JSON.parse(b || '{}') })) }); r.on('error', bad); r.end(JSON.stringify(body)) })
const until = async (f, ms = 8000) => { const t = Date.now(); while (Date.now() - t < ms) { if (f()) return true; await new Promise(r => setTimeout(r, 100)) } return f() }

// first run: set a PIN and turn on
const a = new A.LanChat({ dataDir: dir, chatFn: chat, port }); const s0 = await a.set({ enabled: true, pin: PIN })
assert.ok(s0.running && s0.enabled && s0.hasPin)
const saved = fs.readFileSync(path.join(dir, 'lanchat.json'), 'utf8'); assert.ok(!saved.includes(PIN), 'the PIN is never stored in plain text'); assert.ok(!JSON.stringify(a.status()).includes(PIN), 'status never shows the PIN')
// AIME restarts, but the old copy is still holding the port for a moment
const b = new A.LanChat({ dataDir: dir, chatFn: chat, port })
assert.ok(b.status().enabled && b.status().hasPin, 'on state and PIN were read back from disk')
await b.start()
assert.equal(b.status().running, false); assert.match(b.status().startError, /busy/); assert.equal(b.status().enabled, true, 'still saved as on')
a.stop()   // old copy lets go (stop only closes the server here, the saved file is rewritten by the next line)
fs.writeFileSync(path.join(dir, 'lanchat.json'), saved)   // a crash/kill never runs stop(); keep the file as it was
assert.ok(await until(() => b.status().running), 'it keeps trying and comes back on its own')
assert.equal(b.status().startError, '')
const login = await post('/login', { pin: PIN }); assert.equal(login.code, 200, 'the same PIN still works after the restart')
assert.equal((await post('/login', { pin: '1' + '11111' })).code, 401)
assert.equal((await post('/chat', { messages: [{ role: 'user', content: 'hi' }] }, login.body.token)).body.reply, 'echo: hi')
b.stop(); assert.equal(b.status().running, false)

// a plain restart (nothing holding the port): on + PIN survive
const c = new A.LanChat({ dataDir: dir, chatFn: chat, port }); assert.ok(c.status().enabled); await c.start(); assert.ok(c.status().running && c.status().hasPin); c.stop()
// an unreadable settings file is kept, not overwritten blind
fs.writeFileSync(path.join(dir, 'lanchat.json'), '{broken'); const d = new A.LanChat({ dataDir: dir, chatFn: chat, port }); assert.equal(d.status().enabled, false); assert.ok(fs.existsSync(path.join(dir, 'lanchat.json.bad')))
// server wiring: boot starts it from the saved setting, GET shows the status
const srv = fs.readFileSync(new URL('../src/server.mjs', import.meta.url), 'utf8'); assert.ok(srv.includes('lanchat.start()') && srv.includes("'/api/lanchat'"))
fs.rmSync(dir, { recursive: true, force: true }); console.log('aime_283_lan ok')
