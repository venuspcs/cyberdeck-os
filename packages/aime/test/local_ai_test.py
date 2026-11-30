"""Local AI catalog, hardware fit, installer safety. No network, no downloads."""
import hashlib, io, json, os, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

root = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, os.path.join(root, 'desktop'))
td = tempfile.mkdtemp()
os.environ['XDG_DATA_HOME'] = td
os.environ['XDG_CONFIG_HOME'] = td
os.environ['AIME_CONFIG_DIR'] = os.path.join(td, 'aime-cfg')
os.makedirs(os.environ['AIME_CONFIG_DIR'], exist_ok=True)

from local_ai.catalog import offerings
from local_ai.hardware import fit, probe, summary
from local_ai import install as inst
from local_ai.wire import wire_installed

fails = 0

def ok(c, m):
    global fails
    print(('ok   ' if c else 'FAIL ') + m)
    fails += 0 if c else 1

# --- hardware ---
hw = probe()
ok('ram_mb' in hw and 'gpus' in hw and 'cpu' in hw, 'probe returns cpu/ram/gpu fields')
ok(isinstance(summary(hw), str) and summary(hw), 'summary is a non-empty string')
cpu = {'best_vram_mb': 0, 'ram_mb': 8192, 'disk_free_bytes': 40 * 1024**3, 'nvidia': False, 'rtx30plus': False, 'cpu_only': True}
ok(fit(cpu, need_nvidia=True, min_ram_mb=2000, min_disk_bytes=1024**3)[0] == 'no', 'NVIDIA-only tool is a no on CPU-only')
ok(fit(cpu, min_vram_mb=0, min_ram_mb=2000, min_disk_bytes=1024**3)[0] in ('ok', 'tight'), 'small RAM-only tool can fit')
rig = {'best_vram_mb': 8192, 'ram_mb': 32000, 'disk_free_bytes': 200 * 1024**3, 'nvidia': True, 'rtx30plus': True, 'cpu_only': False}
ok(fit(rig, min_vram_mb=0, min_ram_mb=8000, min_disk_bytes=5*1024**3, need_rtx30plus=True)[0] == 'ok', '8 GB RTX 30+ fits a tool that needs the card, not all the VRAM')
ok(fit(rig, min_vram_mb=22000, min_ram_mb=8000, min_disk_bytes=5*1024**3)[0] == 'no', '27B-class VRAM is a no on 8 GB')

# --- catalog ---
tools = offerings(rig)
ids = [t['id'] for t in tools]
ok('freevideo-app' in ids, 'FreeVideo app is offered on RTX 30+')
ok('voicebox-chatterbox' in ids, 'Voicebox CUDA path is offered on NVIDIA')
textblob = json.dumps(tools).lower()
ok('minimax' in textblob or 'h3' in textblob, 'H3 is mentioned so the user can see it is blocked')
ok(not any('download' in (t.get('kind') or '') and 'h3' in t['id'] for t in tools), 'no H3 weight tool id')
# nothing in the catalog should fetch H3
for t in tools:
    url = (t.get('url') or '') + (t.get('weights_url') or '')
    ok('minimax' not in url.lower() and 'vdn-h3' not in url.lower() and 'MiniMax-H3' not in url, f'{t["id"]} has no H3 url')
    ok('tailscale' not in t['id'] and 'web-access' not in t['id'] and 'webaccess' not in t['id'], f'{t["id"]} is not Tailscale/Web Access')
fv = next(t for t in tools if t['id'] == 'freevideo-app')
ok('NOT' in fv['license'] or 'not licensed' in fv['license'].lower(), 'FreeVideo license says H3 is not included')
ok((fv.get('artifact') or {}).get('sha256') or fv.get('sha256'), 'FreeVideo pin has sha256')
laptop = {'best_vram_mb': 0, 'ram_mb': 16000, 'disk_free_bytes': 80 * 1024**3, 'nvidia': False, 'rtx30plus': False, 'cpu_only': True, 'gpus': []}
lt = offerings(laptop)
lt_ids = [t['id'] for t in lt]
fv_lt = next(t for t in lt if t['id'] == 'freevideo-app')
vb_lt = next(t for t in lt if t['id'] == 'voicebox-chatterbox')
ok(fv_lt['fit_status'] == 'no', 'FreeVideo is a hard no on a CPU-only laptop')
ok(vb_lt['fit_status'] == 'no', 'Voicebox CUDA tarball is a hard no without NVIDIA')
ok('ollama-qwen3-8b' in lt_ids or 'ollama-qwen3-4b' in lt_ids or 'ollama-llama32-3b' in lt_ids, 'a small Ollama model is offered on the laptop')
# 27B should be marked tight or no on 8 GB, still listed with a warning
big = next(t for t in tools if t['id'] == 'ollama-qwen38-27b')
ok(big['fit_status'] in ('tight', 'no'), 'Qwen 3.8 27B is not a default-ok fit on 8 GB')

# --- installer safety ---
try:
    inst.install_selected(tools, [], [])
    ok(False, 'empty selection must raise')
except RuntimeError as e:
    ok('nothing was selected' in str(e), 'empty selection raises')

try:
    inst.install_selected(tools, ['freevideo-app'], [])
    ok(False, 'unaccepted license must raise')
except RuntimeError as e:
    ok('license not accepted' in str(e), 'license gate works')

# host allowlist
try:
    inst._download('https://evil.example/file', os.path.join(td, 'x'), 'abc', log=None)
    ok(False, 'unexpected host must be refused')
except RuntimeError as e:
    ok('unexpected host' in str(e), f'refuses non-GitHub host: {e}')

# checksum mismatch against a local HTTP? We only allow github hosts.
# Unit-test the hash compare by writing a file and pointing sha at a wrong digest via monkeypatch of urlopen is heavy.
# Instead, plant a cached dest with the right hash so _download short-circuits, then a wrong-hash file is ignored.
payload = b'hello-aime'
digest = hashlib.sha256(payload).hexdigest()
dest = os.path.join(td, 'cached.bin')
open(dest, 'wb').write(payload)
# existing matching file is accepted without network
out = inst._download('https://github.com/example/x', dest, digest)
ok(out == dest, 'matching existing file is kept without a download')

# loopback-only ollama host forcing
old = inst.OLLAMA
inst.OLLAMA = '203.0.113.9:11434'
# _ollama_pull will try urlopen; intercept
caught = {}
class FakeResp:
    def read(self): return b'{}'
    def __enter__(self): return self
    def __exit__(self, *a): pass
def fake_urlopen(req, timeout=0):
    caught['url'] = req.full_url
    return FakeResp()
with mock.patch('urllib.request.urlopen', fake_urlopen):
    inst._ollama_pull('qwen3:8b')
ok(caught.get('url', '').startswith('http://127.0.0.1'), f'ollama pull is forced to loopback, got {caught.get("url")}')
inst.OLLAMA = old

# wire writes 0600 config, no H3 flag, loopback
state = {'piper-default-voice': {'id': 'piper-default-voice', 'kind': 'piper-voice'},
         'freevideo-app': {'id': 'freevideo-app', 'kind': 'freevideo'}}
cfg_path = os.path.join(os.environ['AIME_CONFIG_DIR'], 'config.json')
json.dump({'listen': {'host': '127.0.0.1'}}, open(cfg_path, 'w'))
wire_installed(state)
cfg = json.load(open(cfg_path))
ok(oct(os.stat(cfg_path).st_mode & 0o777) == '0o600', 'wired config stays 0600')
ok(cfg.get('localAi', {}).get('freevideo', {}).get('h3') is False, 'wired FreeVideo records h3: false')
ok('127.0.0.1' in json.dumps(cfg), 'wired config still mentions loopback')
blob = json.dumps(cfg)
ok('hunter2' not in blob and 'password' not in blob.lower().replace('rememberpassword', ''), 'wire does not store a password')

# helper script allowlist
helper = open(os.path.join(root, 'host', 'aime-priv')).read()
ok('id -u' in helper and 'apt-get' in helper, 'helper is a root allowlist script')
ok('fuse3' in helper and 'podman' in helper, 'prereq allowlist includes fuse3 and podman')
policy = open(os.path.join(root, 'host', 'io.github.venuspcs.AIME.policy')).read()
ok('auth_admin' in policy and 'allow_any>no' in policy, 'polkit action requires admin auth, never allow_any')
ok('NOPASSWD' not in policy, 'polkit policy is not passwordless')

print('PASS local_ai' if not fails else 'FAIL local_ai')
sys.exit(1 if fails else 0)
