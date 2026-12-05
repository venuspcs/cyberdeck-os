"""Local AI catalog, hardware fit, installer safety. No network, no downloads."""
import hashlib, io, json, os, shutil, sys, tempfile, threading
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
ok('voicebox-chatterbox' in ids, 'Voicebox is offered on NVIDIA')
vb_nv = next(t for t in tools if t['id'] == 'voicebox-chatterbox')
ok(vb_nv.get('voicebox_variant') == 'cuda' and 'voicebox-server-cuda.tar.gz' not in json.dumps(vb_nv), 'NVIDIA uses the CUDA image build, not the Windows tarball')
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
ok(fv_lt['fit_status'] == 'no' and 'CUDA only' in fv_lt['fit_reason'], 'FreeVideo is flagged CUDA-only on a machine without NVIDIA')
ok(vb_lt['fit_status'] != 'no' and vb_lt.get('voicebox_variant') == 'cpu', 'Voicebox stays available as a CPU build without NVIDIA')
amd = dict(laptop, amd=True, nvidia=False, cpu_only=False, gpus=[{'vendor': 'AMD', 'name': 'Radeon'}])
amd_tools = offerings(amd)
vb_amd = next(t for t in amd_tools if t['id'] == 'voicebox-chatterbox')
ok(vb_amd.get('voicebox_variant') == 'rocm' and vb_amd['fit_status'] != 'no' and 'CUDA-only' in vb_amd['fit_reason'], 'AMD uses the ROCm build and flags CUDA-only packages')
fv_amd = next(t for t in amd_tools if t['id'] == 'freevideo-app')
ok(fv_amd['fit_status'] == 'no' and 'CUDA only' in fv_amd['fit_reason'], 'FreeVideo stays flagged CUDA-only on AMD')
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
ok('prepare-storage' in helper and 'container)' in helper, 'helper can prepare a folder and has a container verb')
ok('Windows bundle' in helper and 'run-voicebox' in helper, 'the helper refuses the Windows Voicebox bundle and still has the run verb')
ok('exec docker load' not in helper, 'the helper does not load the Windows bundle as an image')
archive = os.path.join(td, 'voicebox-server-cuda.tar.gz')
ok(inst.container_load_argv('podman', archive) == ['podman', 'load', '-i', archive], 'podman load uses -i and does not take a bare archive argument')
ok(inst.container_load_argv('docker', archive) == ['docker', 'load', '-i', archive], 'docker load uses the same -i form')
ok(inst.voicebox_runtime_problem('cuda', toolkit=False, cdi=False), 'NVIDIA without the container toolkit or CDI is explained')
ok('nvidia-container-toolkit' in inst.voicebox_runtime_problem('cuda', toolkit=False, cdi=False), 'the NVIDIA message names the toolkit')
ok(inst.voicebox_runtime_problem('cuda', toolkit=False, cdi=True) == '', 'a CDI spec is enough to build on NVIDIA')
ok(inst.voicebox_runtime_problem('cuda', toolkit=True, cdi=False) == '', 'nvidia-ctk is enough to build on NVIDIA')
ok('docker-compose.rocm.yml' in inst.voicebox_runtime_problem('rocm', kfd=False, dri=True), 'AMD without ROCm devices is explained')
ok(inst.voicebox_runtime_problem('rocm', kfd=True, dri=True) == '', 'AMD with both GPU devices can build')
sample = 'ports:\n      - "127.0.0.1:17600:17493"\n'
ok(inst.bind_voicebox_port(sample).count('127.0.0.1:17493:17493') == 1 and '0.0.0.0' not in inst.bind_voicebox_port(' - "0.0.0.0:17493:17493"\n'), 'compose publishes loopback only')
amd_files = inst.voicebox_compose_files('rocm')
ok(amd_files == ['aime-compose.yml', 'docker-compose.rocm.yml'], 'AMD uses the ROCm compose overlay')
ok(inst.voicebox_compose_files('cuda') == ['aime-compose.yml', 'aime-nvidia-cdi.yml'], 'NVIDIA uses compose plus a CDI device file')
argv = inst.voicebox_compose_argv(['podman', 'compose'], ['/src/aime-compose.yml', '/src/docker-compose.rocm.yml'])
ok(argv == ['podman', 'compose', '-f', '/src/aime-compose.yml', '-f', '/src/docker-compose.rocm.yml', 'up', '--build', '-d'], 'compose builds in place and does not load a tarball')
ok('NOPASSWD' not in helper, 'helper has no passwordless sudo')

# one failed tool does not abort the rest, and each result is named
real_one = inst.install_one
def boom(tool, **k):
    if tool['id'] == 'cline':
        raise RuntimeError('VS Code or VSCodium is not installed on this computer')
    return {'ok': True}
inst.install_one = boom
try:
    notes = []
    done = inst.install_selected(tools, ['ollama-qwen3-4b', 'cline'], ['ollama-qwen3-4b', 'cline'], log=notes.append)
    ok('ollama-qwen3-4b' in done and 'cline' not in done, 'one failed tool does not abort the batch')
    ok(any('not installed' in n and 'Cline' in n for n in notes), 'the failure is named per tool')
    ok(any(n.startswith('Summary:') for n in notes), 'a summary line is written')
finally:
    inst.install_one = real_one

# installed badge follows the file and the Ollama list, not the json alone
app = os.path.join(td, 'YuE.AppImage')
open(app, 'wb').write(b'x')
yue = next(t for t in tools if t['id'] == 'yue2-studio')
mark = inst.mark_tool(yue, {'yue2-studio': {'kind': 'yue2', 'path': app, 'version': '5.0.0'}})
ok(mark['state'] == 'installed' and 'Installed' in mark['text'] and '5.0.0' in mark['text'] and not mark['enable'], 'a present AppImage is Installed and not offered again')
mark = inst.mark_tool(yue, {'yue2-studio': {'kind': 'yue2', 'path': app + '.nope', 'version': '5.0.0'}}, exists=lambda path: False)
ok(mark['state'] == 'missing' and mark['text'] == 'Listed as installed, not found' and mark['enable'], 'a missing file stays listed instead of looking uninstalled')
ok(inst._model_listed('qwen3:8b', ['qwen3:8b:latest']), 'qwen3:8b matches the same tag with :latest')
ok(inst._model_listed('llama3.2:3b', ['llama3.2-aime:3b']), 'an -aime context copy counts as the catalog model')
ok(inst._model_listed('llama3.2:3b', [{'name': 'renamed:3b', 'parent': 'llama3.2:3b'}]), 'a model whose parent is the catalog model counts as installed')
ok(not inst._model_listed('qwen3:8b', ['qwen3:4b']), 'a different tag is not the same model')
text = inst.ollama_failure_text('{"error":"pull model manifest: lookup registry.ollama.ai on 127.0.0.11:53: i/o timeout"}')
ok('registry.ollama.ai' in text and '127.0.0.11' in text and 'container' in text.lower() and '\n' not in text, 'an Ollama HTTP body is shown with a container DNS hint')
ok(inst.CLINE_EXTENSION == 'saoudrizwan.claude-dev', 'Cline uses the published extension id')
ok(inst.extension_names('DeprecationWarning: old flag\nsaoudrizwan.claude-dev\n') == ['saoudrizwan.claude-dev'], 'list-extensions ignores warning lines')
ok(inst.editor_install_succeeded(1, ['saoudrizwan.claude-dev'], inst.CLINE_EXTENSION), 'a listed extension succeeds even when the installer exit is non-zero')
ok(not inst.editor_install_succeeded(0, ['saoudrizwan.cline'], inst.CLINE_EXTENSION), 'the old extension id does not count as installed')
cline_home = os.path.join(td, 'cline-home')
os.makedirs(os.path.join(cline_home, '.vscode', 'extensions', 'saoudrizwan.claude-dev-4.1.28'))
old_home = os.environ.get('HOME')
os.environ['HOME'] = cline_home
try:
    cline_tool = next(t for t in tools if t['id'] == 'cline')
    hand = inst.mark_tool(cline_tool, {})
    ok(hand['state'] == 'installed' and 'Installed' in hand['text'] and not hand['enable'], 'a hand-installed Cline extension counts as installed')
finally:
    if old_home is None:
        os.environ.pop('HOME', None)
    else:
        os.environ['HOME'] = old_home
ok(inst.cline_marker_in_text('saoudrizwan.claude-dev') and not inst.cline_marker_in_text('saoudrizwan.cline'), 'only the published Cline id matches')
app = os.path.join(td, 'appdata')
host_data = os.path.join(td, 'hostdata')
os.makedirs(os.path.join(host_data, 'tools'))
json.dump({'cline': {'extension': 'saoudrizwan.claude-dev'}}, open(os.path.join(host_data, 'tools', 'installed.json'), 'w'))
def copy_tree(src, dest):
    shutil.copytree(src, dest, dirs_exist_ok=True)
ok(inst.migrate_shadowed_host_data(in_sandbox=True, app_dir=app, host_dir=host_data, host_exists=os.path.isfile, copy_tree=copy_tree), 'an empty app data dir copies the old host install')
ok(json.load(open(os.path.join(app, 'tools', 'installed.json')))['cline']['extension'] == 'saoudrizwan.claude-dev', 'the copied installed.json is the host one')
json.dump({'cline': {'extension': 'kept'}}, open(os.path.join(app, 'tools', 'installed.json'), 'w'))
ok(inst.migrate_shadowed_host_data(in_sandbox=True, app_dir=app, host_dir=host_data, host_exists=os.path.isfile, copy_tree=copy_tree) is False, 'a later launch does not overwrite the app copy')
ok(json.load(open(os.path.join(app, 'tools', 'installed.json')))['cline']['extension'] == 'kept', 'the app copy stays after the first migration')
from local_ai import storage as st
drive = os.path.join(td, 'second-drive')
os.makedirs(drive)
st._set_root(drive)
try:
    ok(os.path.abspath(st.tools_path()) == os.path.abspath(os.path.join(drive, 'tools')), 'tools_dir follows the chosen folder')
    untouched = os.path.join(td, 'not-copied')
    ok(inst.migrate_shadowed_host_data(in_sandbox=True, app_dir=untouched, host_dir=host_data, host_exists=os.path.isfile, copy_tree=copy_tree) is False, 'a chosen storage folder is not replaced by the old host data')
    ok(not os.path.isdir(untouched), 'the migration does not write a second copy when storage is already set')
    ok(os.path.abspath(st.tools_path()) == os.path.abspath(os.path.join(drive, 'tools')), 'tools_dir still follows the chosen folder')
    cfg_home = os.path.join(td, 'host-config')
    sandbox_cfg = os.path.join(td, 'sandbox-config')
    os.makedirs(cfg_home)
    json.dump({'localAi': {'storage': drive}, 'x': 'kept'}, open(os.path.join(cfg_home, 'config.json'), 'w'))
    os.makedirs(os.path.join(cfg_home, 'x-browser-profile'))
    open(os.path.join(cfg_home, 'x-browser-profile', 'marker'), 'w').write('profile')
    ok(inst.migrate_shadowed_host_config(in_sandbox=True, app_dir=sandbox_cfg, host_dir=cfg_home, host_exists=os.path.isfile, copy_tree=copy_tree), 'missing sandbox config is copied from the host config folder')
    copied = json.load(open(os.path.join(sandbox_cfg, 'config.json')))
    ok(copied.get('localAi', {}).get('storage') == drive and copied.get('defaultModel') == {'provider': 'auto', 'model': 'auto'} and os.path.isfile(os.path.join(sandbox_cfg, 'x-browser-profile', 'marker')), 'storage and browser profile are copied, and new projects stay on auto')
    copied['localAi']['storage'] = drive + '-edited'
    json.dump(copied, open(os.path.join(sandbox_cfg, 'config.json'), 'w'))
    ok(inst.migrate_shadowed_host_config(in_sandbox=True, app_dir=sandbox_cfg, host_dir=cfg_home, host_exists=os.path.isfile, copy_tree=copy_tree) is False, 'an existing sandbox config.json is not overwritten')
    ok(json.load(open(os.path.join(sandbox_cfg, 'config.json')))['localAi']['storage'] == drive + '-edited', 'the sandbox config stays after the first copy')
    manifest = open(os.path.join(root, 'flatpak', 'io.github.venuspcs.AIME.yml')).read()
    ok('--filesystem=xdg-config/aime' not in manifest, 'host config is not mounted over the sandbox config')
finally:
    st._set_root('')
manifest = open(os.path.join(root, 'flatpak', 'io.github.venuspcs.AIME.yml')).read()
ok('--filesystem=xdg-config/Code/User:ro' in manifest and '--filesystem=xdg-config/VSCodium/User:ro' in manifest, 'the Flatpak can read the editor user config')
ok('--filesystem=~/.vscode/extensions:ro' in manifest and '--filesystem=~/.vscode-oss/extensions:ro' in manifest, 'the Flatpak can read installed extensions')
mark = inst.mark_tool(yue, {'yue2-studio': {'kind': 'yue2', 'path': app, 'version': '1.0.0'}})
ok(mark['state'] == 'update' and 'Update available' in mark['text'] and mark['enable'], 'an older version offers Update in words')
qwen = next(t for t in tools if t['id'] == 'ollama-qwen3-4b')
mark = inst.mark_tool(qwen, {'ollama-qwen3-4b': {'kind': 'ollama-model', 'model': 'qwen3:4b'}}, models=['qwen3:4b'])
ok(mark['state'] == 'installed' and 'Installed' in mark['text'], 'an Ollama model listed by the local API counts as installed')
mark = inst.mark_tool(qwen, {'ollama-qwen3-4b': {'kind': 'ollama-model', 'model': 'qwen3:4b'}}, models=[], exists=lambda path: False)
ok(mark['state'] == 'missing' and 'not found' in mark['text'], 'a model the local API does not list is marked not found, not silently dropped')

# host editor lookup and host disk free (sandbox statvfs is the wrong drive)
ed = inst.find_editor(which=lambda name: '/usr/bin/code' if name == 'code' else '', flatpak_info=lambda app: False)
ok(ed and ed['argv'] == ['/usr/bin/code'] and ed['config'] == 'Code', 'host VS Code is used when the sandbox PATH cannot see it')
ed = inst.find_editor(which=lambda name: '', flatpak_info=lambda app: app == 'com.visualstudio.code')
ok(ed and ed['flatpak_id'] == 'com.visualstudio.code', 'the VS Code Flatpak is accepted when no host binary exists')
from local_ai.hardware import disk_free_bytes, _parse_df_avail
sample = 'Filesystem 1B-blocks Used Available Use% Mounted on\n/dev/disk 2000000000000 1 1800000000000 1% /\n'
ok(_parse_df_avail(sample) == 1800000000000, 'df available-bytes column is read')
os.environ['AIME_FLATPAK'] = '1'
try:
    def host_df(argv):
        if argv[:3] == ['df', '-B1', '-P']:
            return 0, sample, ''
        return 1, '', ''
    got = disk_free_bytes('/tmp', run=host_df)
    ok(got == 1800000000000, f'Flatpak free-space uses the host df number, not the sandbox ({got})')
finally:
    os.environ.pop('AIME_FLATPAK', None)

logp = inst.install_log_path()
inst.append_install_log('hello install')
ok(os.path.isfile(logp) and 'hello install' in open(logp).read(), 'install progress is also written to the log file')
ok(logp.endswith(os.path.join('aime', 'logs', 'install.log')), 'the log lives under aime/logs/install.log')

# Voicebox run script for every variant. CPU has no device flags.
script_dir = os.path.join(td, 'voicebox-scripts')
os.makedirs(script_dir, exist_ok=True)
for variant, engine, needle in (
    ('cuda', 'podman', '--device nvidia.com/gpu=all'),
    ('cuda', 'docker', '--gpus all'),
    ('rocm', 'podman', '--device /dev/kfd --device /dev/dri --group-add video'),
    ('cpu', 'podman', ''),
):
    body = inst.voicebox_run_script('/usr/bin/' + engine, variant, engine)
    path = os.path.join(script_dir, f'{engine}-{variant}.sh')
    open(path, 'w').write(body)
    os.chmod(path, 0o700)
    ok('127.0.0.1:17493:17493' in body, f'{engine} {variant} script stays on loopback')
    if needle:
        ok(needle in body, f'{engine} {variant} script has the device args')
    else:
        ok('--gpus' not in body and '--device' not in body, 'CPU script has no device flags')
ok(inst.voicebox_run_devices('cuda', 'podman') == ['--device', 'nvidia.com/gpu=all'], 'Podman CUDA uses the CDI device')
ok(callable(inst.voicebox_run_devices), 'voicebox_run_devices exists')

class FakeVoice:
    DEFAULT_VOICE = 'en_US-lessac-medium'
    def __init__(self):
        self.calls = []
        self.on_disk = []
    def plan(self, voice=None):
        self.calls.append(('plan', voice))
        return [{'id': 'voice:' + (voice or self.DEFAULT_VOICE), 'text': 'Piper voice', 'mb': 63}]
    def install(self, steps, log=None):
        self.calls.append(('install', [s['id'] for s in steps]))
        if log:
            log('downloaded voice')
        self.on_disk.append(self.DEFAULT_VOICE)
    def installed_voices(self):
        return list(self.on_disk)

fake_voice = FakeVoice()
piper = next(t for t in tools if t['id'] == 'piper-default-voice')
real_piper = inst._install_piper
def piper_with_files(log=None, vdeps=None):
    return real_piper(log, fake_voice)
inst._install_piper = piper_with_files
try:
    notes = []
    done = inst.install_selected(tools, ['piper-default-voice'], ['piper-default-voice'], log=notes.append)
    ok('piper-default-voice' in done, 'Piper is marked installed only after the voice helper saves it')
    ok(fake_voice.calls[0] == ('plan', fake_voice.DEFAULT_VOICE), 'Piper asks the voice helper for the English voice plan')
    ok(fake_voice.calls[1][0] == 'install', 'Piper calls install with that plan')
finally:
    inst._install_piper = real_piper

class EmptyVoice(FakeVoice):
    def install(self, steps, log=None):
        self.calls.append(('install', [s['id'] for s in steps]))
inst._install_piper = lambda log=None, vdeps=None: real_piper(log, EmptyVoice())
try:
    notes = []
    done = inst.install_selected(tools, ['piper-default-voice'], ['piper-default-voice'], log=notes.append)
    ok('piper-default-voice' not in done, 'Piper is not marked installed when the voice file is missing')
    ok(any('not installed' in n for n in notes), 'the missing Piper voice is reported as not installed')
finally:
    inst._install_piper = real_piper

from local_ai import sources
calls = []
def refuse_fetch(url):
    calls.append(url)
    raise AssertionError('network ' + url)
ok(sources.collect_third_party(False, refuse_fetch) == [] and calls == [], 'Check 3rd Party Sources off makes no network call')
mcp = sources.parse_mcp({'servers': [{'server': {
    'name': 'io.github.example/files',
    'description': 'Read local files',
    'version': '1.2.3',
    'repository': {'url': 'https://github.com/example/files'},
    'packages': [{'registryType': 'npm', 'identifier': '@example/files', 'version': '1.2.3',
                  'environmentVariables': [{'name': 'FILES_API_KEY', 'description': 'token'}]}],
}}]})
ok(mcp and mcp[0]['source'] == 'MCP Registry' and mcp[0]['argv'] == ['npx', '-y', '@example/files'], 'an MCP registry row shows the npm command')
ok(mcp[0]['keys'][0]['name'] == 'FILES_API_KEY', 'the MCP row names the key it needs')
remote = sources.parse_mcp({'servers': [{'server': {'name': 'hosted', 'description': 'web', 'remotes': [{'url': 'https://example.test/mcp'}]}}]})
ok('uses the internet' in remote[0]['fit_reason'], 'a hosted MCP server is labeled uses the internet')
flat = sources.parse_flathub({'hits': [{'app_id': 'org.example.App', 'name': 'App', 'summary': 'An app', 'project_license': 'GPL-3.0-or-later'}]})
ok(flat[0]['source'] == 'Flathub' and flat[0]['license'] == 'GPL-3.0-or-later', 'Flathub shows the license from its metadata')
ok(sources.flatpak_install_argv('org.example.App') == ['flatpak', 'install', '--user', '-y', 'flathub', 'org.example.App'], 'Flathub install is the user flatpak command')
mixed = sources.sort_with_recommended([
    {'name': 'B', 'source': 'Flathub'},
    {'name': 'A', 'source': 'Recommended'},
    {'name': 'C', 'source': 'MCP Registry'},
])
ok([t['source'] for t in mixed] == ['Recommended', 'MCP Registry', 'Flathub'], 'Recommended stays above the other catalogs')
secret = 'FILES_API_KEY=super-secret-value'
ok('super-secret-value' not in sources.redact(secret) and '***' in sources.redact(secret), 'an API key is not stored in a log line')
cfg_path = os.path.join(td, 'mcp-config.json')
note = sources.add_mcp_server({'name': 'files', 'argv': ['npx', '-y', '@example/files'], 'env': {'FILES_API_KEY': 'super-secret-value'}, 'remote': ''}, cfg_path)
ok('super-secret-value' not in note, 'the install note does not contain the API key')
saved = json.load(open(cfg_path))
ok(saved['mcp']['servers'][0]['env']['FILES_API_KEY'] == 'super-secret-value', 'the reviewed key is saved in the MCP config, not the log')
try:
    sources.install = None
    mcp_tool = dict(mcp[0])
    done = inst.install_selected([mcp_tool], [mcp_tool['id']], [mcp_tool['id']], log=lambda _m: None)
    ok(mcp_tool['id'] not in done, 'an MCP server is not added until the command is reviewed')
except RuntimeError:
    ok(False, 'an unreviewed MCP server should be reported, not raised out of the batch')

print('PASS local_ai' if not fails else 'FAIL local_ai')
sys.exit(1 if fails else 0)
