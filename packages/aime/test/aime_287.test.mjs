// AIME 2.8.7: gpsd with no devices means "No GPS found"
import assert from 'node:assert/strict'
import net from 'node:net'
import * as F from '../src/features286.mjs'
async function withMock(mode, fn) {
  const srv = net.createServer(s => {
    s.write('{"class":"VERSION","release":"3.25"}\r\n')
    s.on('data', d => { const t = d.toString()
      if (t.includes('?DEVICES')) s.write(mode === 'empty' ? '{"class":"DEVICES","devices":[]}\r\n' : '{"class":"DEVICES","devices":[{"class":"DEVICE","path":"/dev/ttyACM0"}]}\r\n')
      if (t.includes('?WATCH') && mode === 'fix') s.write('{"class":"TPV","mode":3,"lat":30.55,"lon":-87.71}\r\n') })
    s.on('error', () => {})
  })
  try { await new Promise((r, j) => { srv.once('error', j); srv.listen(2947, '127.0.0.1', r) }) } catch { console.log('port 2947 busy; skipped ' + mode); return }
  try { await fn() } finally { await new Promise(r => srv.close(r)) }
}
const noSerial = () => ({ ok: false, out: '' })
await withMock('empty', async () => { const r = await F.gpsRead({ hostRun: noSerial, timeout: 1500 }); assert.equal(r.found, false); assert.match(r.message, /No GPS found/) })
await withMock('nofix', async () => { const r = await F.gpsRead({ hostRun: noSerial, timeout: 1500 }); assert.equal(r.found, true); assert.equal(r.fix, false); assert.match(r.message, /GPS found, no fix yet/) })
await withMock('fix', async () => { const r = await F.gpsRead({ hostRun: noSerial, timeout: 1500 }); assert.equal(r.found, true); assert.equal(r.lat, 30.55) })
console.log('aime_287 ok')
