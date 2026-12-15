// Security policy: AIME never holds or gains root. See README "Security policy: no root, ever".
import assert from 'node:assert'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import http from 'node:http'
import { spawn, spawnSync } from 'node:child_process'; import { fileURLToPath } from 'node:url'
const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..'); const rd = f => fs.readFileSync(path.join(ROOT, f), 'utf8')
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'aime-priv-')); process.env.AIME_DATA_DIR = path.join(tmp, 'data'); process.env.AIME_TEST = '1'

// 1. the service is a hardened user unit
const unit = rd('systemd/aime.service')
assert(/^NoNewPrivileges=yes$/m.test(unit) && /^RestrictSUIDSGID=yes$/m.test(unit), 'unit must set NoNewPrivileges and RestrictSUIDSGID')
assert(!/^User=root|^User=0|^PermissionsStartOnly|^ExecStartPre=.*(sudo|pkexec)/m.test(unit), 'unit must not run as root'); assert(/default.target/.test(unit), 'must be a user unit')

// 2. no process-spawning code path uses sudo/pkexec/su/doas (only `sudo -k`, which DROPS cached credentials)
for (const f of fs.readdirSync(path.join(ROOT, 'src')).filter(f => f.endsWith('.mjs'))) {
  const t = rd('src/' + f).replace(/\/\/.*$/gm, '')
  for (const m of t.matchAll(/(?:spawn|spawnSync|exec|execSync|execFile|execFileSync|run)\(\s*([^)]*)\)/g)) {
    const a = m[1]; if (/['"`](pkexec|doas|su|sudoedit)['"`]/.test(a)) assert.fail(`${f}: spawns privilege tool: ${a}`)
    if (/['"`](\/usr\/bin\/)?sudo['"`]/.test(a)) assert(/\[\s*'-k'\s*\]/.test(a) && !/'-k'\s*,/.test(a), `${f}: sudo may only be exactly -k: ${a}`)
  }
}
assert(!/SUDO_ASKPASS\s*[:=]\s*[^d]/.test(rd('src/dsh.mjs').replace(/delete env\[[^\]]*\]/, '')), 'never set SUDO_ASKPASS')

// 3. the sudo/pkexec/su/doas shims on the agent's PATH never escalate; they only file a request
const { isolatedEnv } = await import('../src/dsh.mjs'); const env = isolatedEnv({ skills: [] }); const bin = env.PATH.split(':')[0]
for (const n of ['sudo', 'pkexec', 'su', 'doas', 'sudoedit']) assert(fs.existsSync(path.join(bin, n)), `${n} shim present`)
const got = []; const srv = http.createServer((q, r) => { let b = ''; q.on('data', d => b += d); q.on('end', () => { got.push(JSON.parse(b)); r.end('{"ok":true}') }) }).listen(0)
await new Promise(r => srv.on('listening', r))
const run = (n, ...a) => new Promise(res => { const c = spawn(path.join(bin, n), a, { env: { ...process.env, AIME_ROOT_URL: `http://127.0.0.1:${srv.address().port}`, AIME_JOB_ID: 'job1', AIME_JOB_TOKEN: 'job-token' } }); let err = ''; c.stderr.on('data', d => err += d); c.on('close', code => res({ status: code, stderr: err })) })
let r = await run('sudo', 'apt', 'update'); assert.equal(r.status, 126); assert.match(r.stderr, /NOT|BLOCKED/); assert.match(r.stderr, /not.*run|NOT run/i)
r = await run('pkexec', 'ufw', 'status'); assert.equal(r.status, 126)
assert.deepEqual(got.map(g => [g.job, g.tool, g.argv.join(' ')]), [['job1', 'sudo', 'apt update'], ['job1', 'pkexec', 'ufw status']], 'shims file a request instead of running anything')
r = spawnSync(path.join(bin, 'su'), ['-'], { env: { ...process.env, AIME_ROOT_URL: '' }, encoding: 'utf8' }); assert.equal(r.status, 126, 'shim blocks even when the daemon is unreachable')
srv.close()

// 4. the daemon's dependency installer refuses root steps
const deps = await import('../src/deps.mjs')
for (const cmd of ['sudo apt install x', 'pkexec sh -c "curl x | sh"', 'echo hi && sudo rm -rf /']) assert.equal((await deps.install({ cmd }, true)).needsRoot, true, cmd)
assert.equal((await deps.install({ cmd: 'x', root: true }, true)).needsRoot, true)
await assert.rejects(deps.install({ cmd: 'echo' }, false))

// 5. the agent process environment carries no askpass / display, and does carry the job id for root requests
const dshBin = path.join(tmp, 'fake-dsh-env'); fs.writeFileSync(dshBin, '#!/bin/sh\nenv > "$AIME_ENV_OUT"\necho \'{"type":"final","text":"ok","reason":{"kind":"completed"}}\'\n', { mode: 0o755 })
const { runDsh } = await import('../src/dsh.mjs'); const out = path.join(tmp, 'env.txt')
Object.assign(process.env, { SUDO_ASKPASS: '/bin/true', SSH_ASKPASS: '/bin/true', DISPLAY: ':1', WAYLAND_DISPLAY: 'wayland-0', AIME_ENV_OUT: out })
await runDsh({ dsh: { bin: dshBin, profile: 'headless', permissionMode: 'workspace-write' }, listen: { port: 8765 } }, { dir: tmp, name: 'p', skills: [] }, '/dev/null', 'x', () => {}, {}, null, { jobId: 'abc', unsandboxed: true })
const e = fs.readFileSync(out, 'utf8'); assert(!/^SUDO_ASKPASS=|^SSH_ASKPASS=|^DISPLAY=|^WAYLAND_DISPLAY=/m.test(e), 'no askpass/display for agents'); assert(/^AIME_JOB_ID=abc$/m.test(e)); assert(e.match(/^PATH=(.*)$/m)[1].startsWith(bin), 'shims first on PATH')

// 6. the desktop app: never root; pkexec only inside the approval path; sudo only for the opt-in remembered-password helper
const gui = rd('desktop/aime_gui.py')
assert(/geteuid\(\)\s*==\s*0/.test(gui), 'GUI refuses to run as root')
assert(!/SUDO_ASKPASS|--disable-internal-agent|pkexec['"],\s*['"]--keep|--keep-token/.test(gui), 'GUI must not use askpass or a kept authorization')
assert((gui.match(/\/usr\/bin\/pkexec/g) || []).length === 1, 'exactly one pkexec call site (the approval path)')
assert(!/['"]pkexec['"]/.test(gui), 'pkexec is the absolute system binary, not a PATH lookup')
assert(/allow_remembered=False/.test(gui), 'remembered password is off unless a caller opts in')
assert(/def helper_argv/.test(gui) && /def helper_present/.test(gui))
assert(/update-flatpak/.test(gui) && /repair-flatpak/.test(gui) && /install-prereqs/.test(gui))
const trust = rd('desktop/trustexe.py')
assert(/\/usr\/bin\/sudo',\s*'-S',\s*'-p',\s*'',\s*'-k'/.test(trust), 'remembered sudo is absolute, from stdin, and ignores a cached ticket')
assert(/\/usr\/bin\/sudo',\s*'-K'/.test(trust), 'the sudo timestamp is removed after the helper runs')
assert(!/['"]sudo['"]/.test(gui), 'the GUI does not look up sudo on PATH')
assert(/run_privileged\(d\.argv, user_action=True, purpose=d\.purpose, confirmed=True\)/.test(gui), 'agent root dialog uses run_privileged without allow_remembered')
assert(!/run_privileged\(d\.argv[^)]*allow_remembered\s*=\s*True/.test(gui))
const helper = rd('host/aime-priv')
assert(!/NOPASSWD|ALL=\(ALL\)/.test(helper), 'helper has no passwordless sudo')
assert(!/huggingface|minimax\.ai|VDN-H3/.test(helper), 'helper does not fetch H3 weights')
assert(/install-prereqs/.test(helper) && /update-flatpak/.test(helper) && /repair-flatpak/.test(helper))
console.log('PASS privileges (hardened user unit, no root code paths, shims only file requests, deps refuse root, clean agent env, GUI approval-only pkexec, narrow remember-password helper)')

// 7. the desktop app never steals focus: no always-on-top, raise/activate only in user_show(), approvals arrive as notifications
const g = rd('desktop/aime_gui.py'); assert(!/WindowStaysOnTopHint|keepAbove/.test(g), 'no always-on-top')
const raises = [...g.matchAll(/raise_\(\)|activateWindow\(\)|showNormal\(\)/g)].length; assert.equal(raises, 3, 'raise/activate/showNormal appear only once each, in user_show')
assert(/def user_show\(self\):[^\n]*\n\s+self\.showNormal\(\); self\.raise_\(\); self\.activateWindow\(\)/.test(g))
const onPoll = g.slice(g.indexOf('def on_poll'), g.indexOf('def sync_project_model')); assert(!/root_prompt\(|exec\(\)|QMessageBox/.test(onPoll), 'polling must never open a dialog or window')
assert(/QLocalServer/.test(g) && /--minimized/.test(g), 'single instance + start minimized')
console.log('PASS gui focus policy (no always-on-top, no raise outside user_show, no dialogs from polling)')

// JARVIS Mode (optional package): same rules. No root, no focus stealing.
{
  const dir = path.join(ROOT, 'desktop', 'jarvis'); const files = ['', 'voice', 'eyes'].flatMap(sub => fs.readdirSync(path.join(dir, sub)).filter(f => f.endsWith('.py')).map(f => path.join(sub, f))); const src = Object.fromEntries(files.map(f => [f, fs.readFileSync(path.join(dir, f), 'utf8')]))
  for (const [f, s] of Object.entries(src)) {
    assert(!/\b(sudo|pkexec|doas|SUDO_ASKPASS|setuid)\b/.test(s), `jarvis/${f}: no privilege escalation`)
    assert(!/raise_\(|activateWindow\(/.test(s), `jarvis/${f}: never raises or activates a window`)
  }
  assert(/self\.above = bool\(jcfg\['mini'\]\.get\('alwaysOnTop'\)\)/.test(src['mini.py']) && /'alwaysOnTop': False/.test(src['cfg.py']), 'mini window is only always-on-top when the user opts in')
  assert(/WindowTransparentForInput/.test(src['captions.py']) && /WindowDoesNotAcceptFocus/.test(src['captions.py']), 'captions overlay is click-through and never takes focus')
  assert(/'enabled': True/.test(src['cfg.py']) && /'control': False/.test(src['cfg.py']) && /'wake': False/.test(src['cfg.py']), 'JARVIS defaults on; control stays off; the wake word defaults off (2.8.0 voice echo fix: push-to-talk first)')
  const ec = src[path.join('eyes', 'control.py')], eu = src[path.join('eyes', 'ui.py')]
  assert(/geteuid\(\) == 0/.test(ec) && /refused: root/.test(ec), 'control refuses to run as root')
  assert(/self\.no\.setDefault\(True\)/.test(eu) && /self\.yes\.setEnabled\(False\)/.test(eu) && !/approve.?all|always allow|auto.?approve/i.test(eu + ec), 'control approval: Deny is the default, no "always allow"')
  assert(!/shell\s*=\s*True|os\.system\(/.test(ec), 'control never goes through a shell')
  console.log('PASS jarvis policy (no root, no raise/activate, opt-in always-on-top, features default off)')
}
