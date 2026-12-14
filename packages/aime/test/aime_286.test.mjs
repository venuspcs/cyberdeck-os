// AIME 2.8.6
import assert from 'node:assert/strict'
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'
import { fileURLToPath } from 'node:url'
import * as F from '../src/features286.mjs'
import * as ADD from '../src/addons.mjs'
import * as EX from '../src/extras.mjs'
const HERE = path.dirname(fileURLToPath(import.meta.url))
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'aime286-'))
// add-ons for labels + towns are downloads
const ids = ADD.catalog('x86_64').map(a => a.id); assert.ok(ids.includes('map-fonts') && ids.includes('places'))
// places search prefers exact, and places inside the map
const row = (n, lat, lon, pop, adm = 'AL') => ['1', n, n, '', String(lat), String(lon), 'P', 'PPL', 'US', '', adm, '', '', '', String(pop)].join('\t')
const txt = [row('Robertsdale', 30.55, -87.71, 5894), row('Roberts', 44.0, -92.0, 100, 'MN'), row('Mobile', 30.69, -88.04, 187000)].join('\n')
const r = F.searchPlaces(txt, 'roberts'); assert.equal(r[0].name, 'Roberts'); assert.equal(r[1].name, 'Robertsdale')
assert.equal(F.searchPlaces(txt, 'roberts', { bbox: [-88.1, 30.2, -87.3, 31.4] })[0].name, 'Robertsdale')
assert.deepEqual(F.searchPlaces(txt, ''), [])
assert.equal(F.glyphPath('/f', 'Noto Sans Regular', '0-255'), '/f/Noto Sans Regular/0-255.pbf'); assert.equal(F.glyphPath('/f', '../x', '0-255'), ''); assert.equal(F.glyphPath('/f', 'Noto Sans Regular', 'a'), '')
const h = EX.viewerHtml('baldwin-al', { fonts: true }); assert.match(h, /glyphs/); assert.match(h, /roadname/); assert.match(h, /Find a town/); assert.match(h, /\/maps\/gps/)
assert.match(EX.viewerHtml('x'), /Map labels.*add-on/)
// GPS NMEA
const gga = F.parseNmea('$GPGGA,123519,3033.2280,N,08742.7160,W,1,08,0.9,17.2,M,-30.0,M,,*5B'); assert.ok(Math.abs(gga.lat - 30.5538) < 1e-3 && Math.abs(gga.lon + 87.7119) < 1e-3)
assert.equal(F.parseNmea('$GPGGA,123519,,,,,0,00,,,,,,,')  , null)
const rmc = F.parseNmea('$GNRMC,123519,A,3033.2280,N,08742.7160,W,0.0,0.0,131226,,,A'); assert.ok(rmc && rmc.lat > 30)
{ const none = await F.gpsRead({ hostRun: () => ({ ok: false, out: '' }), timeout: 500 }); assert.equal(none.found, false); assert.match(none.message, /No GPS found/) }
// team edits
const root = path.join(tmp, 'proj'); fs.mkdirSync(root); fs.writeFileSync(path.join(root, 'notes.txt'), 'one\ntwo\n')
assert.throws(() => F.safeJoin(root, '../etc/passwd'), /inside/); assert.throws(() => F.safeJoin(root, '/etc/passwd'), /inside/)
fs.symlinkSync('/etc', path.join(root, 'link')); assert.throws(() => F.safeJoin(root, 'link/hosts'), /links/)
assert.deepEqual(F.listProjectFiles(root), ['notes.txt'])
const edits = F.parseEdits('here: [{"path":"notes.txt","content":"one\\nTWO\\n"},{"path":"new/a.txt","content":"hi\\n"},{"path":"../x","content":"bad"}]'); assert.equal(edits.length, 3)
const S = new F.EditStore(tmp); const made = S.propose(root, 't', edits)
assert.equal(made[2].status, 'rejected'); assert.match(made[0].diff, /-two/); assert.match(made[0].diff, /\+TWO/)
assert.equal(fs.readFileSync(path.join(root, 'notes.txt'), 'utf8'), 'one\ntwo\n', 'nothing written before approval')
S.approve(made[0].id); assert.equal(fs.readFileSync(path.join(root, 'notes.txt'), 'utf8'), 'one\nTWO\n')
S.approve(made[1].id); assert.ok(fs.existsSync(path.join(root, 'new/a.txt')))
S.undo(); assert.ok(!fs.existsSync(path.join(root, 'new/a.txt')), 'undo removes a new file')
S.undo(made[0].id); assert.equal(fs.readFileSync(path.join(root, 'notes.txt'), 'utf8'), 'one\ntwo\n', 'undo restores the old text')
S.reject(made[0].id)
{ const m2 = S.propose(root, 't', [{ path: 'notes.txt', content: 'x\n' }]); fs.writeFileSync(path.join(root, 'notes.txt'), 'changed\n'); assert.throws(() => S.approve(m2[0].id), /changed since/) }
// weekly security diff
assert.equal(F.diffScans(null, { local: [], lan: {} })[0].kind, 'first')
const prev = { local: ['tcp/22'], lan: { '198.51.100.5': [80] } }, cur = { local: ['tcp/22', 'tcp/11434'], lan: { '198.51.100.5': [80, 445], '198.51.100.9': [22] } }
const d = F.diffScans(prev, cur).map(x => x.kind); assert.deepEqual(d.sort(), ['new-device', 'new-port', 'new-port'])
{ let t = 1.7e12; const SS = new F.SecuritySchedule(tmp, { run: async () => ({ listening: [], lan: [], findings: [] }), now: () => t }); assert.equal(SS.public().enabled, false); SS.set({ enabled: true }); assert.equal(SS.due(), true); await SS.tick(); assert.equal(SS.public().lastRun, 1.7e12); assert.equal(SS.due(), false); t += 8 * 86400000; assert.equal(SS.due(), true); SS.set({ enabled: false }); assert.equal(SS.due(), false) }
// bot image
assert.ok(F.wantsImage('draw a flyer for my post')); assert.ok(!F.wantsImage('summarize the news'))
// wiring
const srv = fs.readFileSync(path.join(HERE, '../src/server.mjs'), 'utf8')
for (const x of ["'/api/maps/places'", "'/api/maps/gps'", "'/maps/gps'", "'/api/team/edits'", "'/api/team/shared'", "'/api/security/schedule'", "'/api/bots/image'", "'/api/peer/team-work'", 'b.share === true', 'b.editFiles === true']) assert.ok(srv.includes(x), x)
assert.match(fs.readFileSync(path.join(HERE, '../src/guard.mjs'), 'utf8'), /\/api\/peer\/team-work/)
fs.rmSync(tmp, { recursive: true, force: true }); console.log('aime_286 ok')
