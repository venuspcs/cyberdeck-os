"""Local AI storage location, free-space check, and safe move. No network, no root."""
import os, shutil, sys, tempfile

root = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, os.path.join(root, 'desktop'))
td = tempfile.mkdtemp()
os.environ['XDG_DATA_HOME'] = os.path.join(td, 'data')
os.environ['XDG_CONFIG_HOME'] = os.path.join(td, 'config')
os.environ['AIME_CONFIG_DIR'] = os.path.join(td, 'config', 'aime')
os.environ['HOME'] = td
os.makedirs(os.environ['AIME_CONFIG_DIR'], exist_ok=True)

from local_ai import storage as st

fails = 0

def ok(c, m):
    global fails
    print(('ok   ' if c else 'FAIL ') + m)
    fails += 0 if c else 1

class Hooks:
    def __init__(self, confirm=True):
        self.events = []
        self.confirm_ok = confirm
    def stop(self, log):
        log('Stopping Ollama user service and AIME containers.')
        self.events.append('stop')
        return [{'kind': 'user-unit', 'name': 'ollama'}]
    def start(self, stopped, log):
        log('Starting services.')
        self.events.append(('start', list(stopped)))
    def confirm(self, stopped, log):
        log('Checking that Ollama sees the models.')
        self.events.append('confirm')
        return self.confirm_ok

# default stays the usual per-user tools directory
ok(st.configured_root() == '', 'no storage path is configured by default')
ok(st.tools_path() == os.path.join(os.environ['XDG_DATA_HOME'], 'aime', 'tools'), 'default tools path is unchanged')

# network mounts are refused; a local ext4 path is accepted
mounts = [('/', 'ext4'), ('/mnt/nas', 'nfs4'), ('/mnt/disk', 'ext4')]
nas = st.validate('/mnt/nas/aime', mounts=mounts)
ok(not nas['ok'] and not nas['local'] and 'network' in nas['error'].lower(), 'network mount is refused')
local = os.path.join(td, 'disk', 'aime')
os.makedirs(os.path.dirname(local))
good = st.validate(local, mounts=[(td, 'ext4')])
ok(good['ok'] and good['writable'] and not good['needs_root'], 'a folder the user can create is accepted without root')
locked = os.path.join(td, 'locked')
os.makedirs(locked, mode=0o555)
try:
    need = st.validate(os.path.join(locked, 'aime'), mounts=[(td, 'ext4')])
    ok(need['ok'] and need['needs_root'] and not need['writable'], 'a folder the user cannot write needs the password helper, not a silent failure')
finally:
    os.chmod(locked, 0o755)

unknown = st.validate(os.path.join(td, 'mystery'), mounts=[])
ok(unknown['ok'] and unknown['warning'], 'an undetectable mount is allowed with a warning')

# /run is system, except removable disks and the Flatpak document portal.
ok(st._system_path('/run') and st._system_path('/run/user/1000/bus'), '/run stays a system location')
ok(not st._system_path('/media/disk/Data') and not st._system_path('/run/media/disk/Data') and not st._system_path('/mnt/disk/Data'), 'removable and extra disks are not system locations')
portal = '/run/user/1000/doc/abc123/Data'
ok(not st._system_path(portal) and st.is_document_portal(portal), 'a document-portal path is not called a system location')
host = os.path.join(td, 'second-drive', 'Data')
os.makedirs(host)
picked = st.validate(portal, mounts=[(td, 'ext4')], xattr=lambda p: host if p == os.path.abspath(portal) else '')
ok(picked['ok'] and picked['writable'] and picked['path'] == host and not picked['error'], 'a portal folder resolves to the host path and is accepted')
via_bus = st.validate(portal, mounts=[(td, 'ext4')], xattr=lambda _p: '', dbus=lambda doc: host if doc == 'abc123' else '')
ok(via_bus['ok'] and via_bus['path'] == host, 'GetHostPaths can supply the host folder')
unresolved = st.validate(portal, mounts=[], xattr=lambda _p: '', dbus=lambda _doc: '')
ok(not unresolved['ok'] and 'system location' not in unresolved['error'].lower(), 'an unresolved portal path is not rejected as a system folder')
sample = "({'abc123': [byte 47, byte 109, byte 101, byte 100, byte 105, byte 97, byte 47, byte 100, byte 105, byte 115, byte 107]},)"
ok(st.parse_host_paths(sample).get('abc123') == '/media/disk', 'a GetHostPaths byte list becomes a host path')
manifest = open(os.path.join(os.path.dirname(__file__), '..', 'flatpak', 'io.github.venuspcs.AIME.yml')).read()
ok('--filesystem=/media' in manifest and '--filesystem=/run/media' in manifest and '--filesystem=/mnt' in manifest and not __import__('re').search(r'--filesystem=host(:r[ow])?\s*$', manifest, __import__('re').M), 'a chosen drive under /media, /mnt, or /run/media is visible, and the rest of the disk is not')

# free space is shown next to the size and warns when the tool will not fit
cell = st.size_cell('~5.2 GB', 5_200_000_000, 20_000_000_000)
ok('free' in cell and 'not enough' not in cell, 'free space is shown next to the size')
tight = st.size_cell('~18 GB', 18_000_000_000, 1_000_000_000)
ok('free' in tight and 'not enough free space' in tight, 'a tool larger than the free space is warned')

# overlap with the current downloads is refused
src_tools = st.tools_path()
os.makedirs(src_tools, exist_ok=True)
open(os.path.join(src_tools, 'blob.bin'), 'wb').write(b'abc')
ok(not st.destination_ok(src_tools, st.inventory()), 'cannot store downloads inside the current tools folder')

def plant(path, payload):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'wb').write(payload)

# same-filesystem move is a rename; old path is gone only after services confirm
old_models = os.path.join(td, 'data', 'ollama', 'models')
plant(os.path.join(old_models, 'qwen.blob'), b'model-bytes')
plant(os.path.join(src_tools, 'app.AppImage'), b'app-bytes')
link = os.path.join(src_tools, 'alias')
os.symlink(os.path.join(src_tools, 'app.AppImage'), link)
venv = os.path.join(td, 'data', 'aime', 'venvs', 'box')
os.makedirs(os.path.join(venv, 'bin'))
open(os.path.join(venv, 'pyvenv.cfg'), 'w').write('home = ' + venv + '\n')
open(os.path.join(venv, 'bin', 'run'), 'w').write('#!' + os.path.join(venv, 'bin', 'python') + '\nprint(1)\n')
os.chmod(os.path.join(venv, 'bin', 'run'), 0o755)
dest = os.path.join(td, 'new-drive', 'aime')
os.makedirs(os.path.dirname(dest))
logs = []
hooks = Hooks()
st.migrate(dest, log=logs.append, hooks=hooks, sources={
    'tools': src_tools,
    'ollama': old_models,
    'venvs': os.path.dirname(venv),
}, free_bytes=10**12)
ok(any('rename' in line.lower() for line in logs), 'same-drive move says it is a rename')
ok(os.path.isfile(os.path.join(dest, 'tools', 'app.AppImage')), 'tools arrived in the new folder')
ok(os.path.isfile(os.path.join(dest, 'ollama', 'models', 'qwen.blob')), 'ollama models arrived in the new folder')
ok(not os.path.exists(src_tools), 'old tools path is removed only after the move is confirmed')
ok(hooks.events[0] == 'stop' and hooks.events[-1] == 'confirm', 'services stop before the move and are checked after')
ok(st.configured_root() == dest, 'the new folder is saved in AIME config')
env_text = open(os.path.join(os.environ['XDG_CONFIG_HOME'], 'environment.d', 'aime-local-ai.conf')).read()
ok('OLLAMA_MODELS=' in env_text and 'HF_HOME=' in env_text, 'OLLAMA_MODELS and HF_HOME point at the new folder')
cfg_v = open(os.path.join(dest, 'venvs', 'box', 'pyvenv.cfg')).read()
ok(dest in cfg_v and venv not in cfg_v, 'venv config is rewritten to the new folder')
ok('password' not in env_text.lower(), 'storage env holds paths, not a password')

# copy path: checksum must match, and a failed service check rolls back without deleting the old copy
src2 = os.path.join(td, 'copy-src', 'tools')
plant(os.path.join(src2, 'w.bin'), b'weights')
dest2 = os.path.join(td, 'copy-dst')
os.makedirs(dest2)
logs2 = []
bad = Hooks(confirm=False)
try:
    st.migrate(dest2, log=logs2.append, hooks=bad, sources={'tools': src2}, free_bytes=10**12, same_fs=lambda a, b: False)
    ok(False, 'a failed service check must not report success')
except st.StorageError as e:
    ok('roll' in str(e).lower() or 'see the models' in str(e).lower(), f'failure rolls back: {e}')
ok(os.path.isfile(os.path.join(src2, 'w.bin')), 'old copy is kept when the move fails')
ok(not os.path.exists(os.path.join(dest2, 'tools', 'w.bin')), 'partial new copy is removed on rollback')
ok(st.configured_root() == dest, 'config stays on the previous folder after rollback')

# not enough free space refuses before stopping services
src3 = os.path.join(td, 'big', 'tools')
plant(os.path.join(src3, 'big.bin'), b'x' * 1000)
logs3 = []
quiet = Hooks()
try:
    st.migrate(os.path.join(td, 'too-small'), log=logs3.append, hooks=quiet, sources={'tools': src3}, free_bytes=10, same_fs=lambda a, b: False)
    ok(False, 'a too-small drive must be refused')
except st.StorageError as e:
    ok('space' in str(e).lower(), f'not enough space: {e}')
ok(quiet.events == [], 'services are not stopped when the drive is too small')
ok(os.path.isfile(os.path.join(src3, 'big.bin')), 'files stay put when space is short')

# resume finishes a copy that was interrupted after the first verified item, then deletes the old copy
src4 = os.path.join(td, 'resume-src', 'tools')
plant(os.path.join(src4, 'a.bin'), b'alpha')
dest4 = os.path.join(td, 'resume-dst')
os.makedirs(dest4)
try:
    st.migrate(dest4, log=lambda m: None, hooks=Hooks(), sources={'tools': src4}, free_bytes=10**12,
               same_fs=lambda a, b: False, pause_after='verified')
    ok(False, 'pause must interrupt the move')
except st.MigratePaused:
    ok(True, 'an interrupted move can be resumed')
ok(os.path.isfile(os.path.join(src4, 'a.bin')), 'old copy remains while the move is unfinished')
ok(st.journal_open(), 'a journal is left so the move can resume')
logs4 = []
st.resume(log=logs4.append, hooks=Hooks())
ok(os.path.isfile(os.path.join(dest4, 'tools', 'a.bin')), 'resume keeps the verified copy')
ok(not os.path.exists(src4), 'old copy is deleted only after resume confirms the move')
ok(not st.journal_open(), 'the journal is cleared when the move finishes')
ok(open(os.path.join(dest4, 'tools', 'a.bin'), 'rb').read() == b'alpha', 'resumed file matches the original bytes')

print('PASS local_ai_storage' if not fails else 'FAIL local_ai_storage')
shutil.rmtree(td, ignore_errors=True)
sys.exit(1 if fails else 0)
