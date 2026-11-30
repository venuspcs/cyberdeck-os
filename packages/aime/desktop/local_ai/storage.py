"""Where Local AI downloads live, and a safe move onto another folder or drive.

The default is the usual per-user locations (nothing in config). A chosen folder
receives tools, Ollama models, Hugging Face caches, virtualenvs, voices, and
container data this installer owns. A move checks free space, stops the Ollama
user service and aime-* containers, renames on the same drive or copies and
checksums across drives, rewrites paths, restarts services, and only then
deletes the old copy. A failure rolls back. An interrupted move resumes from
its journal.
"""
from __future__ import annotations
import hashlib, json, os, re, shutil, subprocess, time, urllib.request

MARGIN = 64 * 1024 * 1024
NETWORK_FS = frozenset({
    'nfs', 'nfs4', 'cifs', 'smb3', 'smbfs', 'fuse.sshfs', 'fuse.rclone', 'davfs',
    'fuse.davfs', 'afpfs', 'ncpfs', 'fuse.curlftpfs', 'glusterfs', 'ceph', '9p',
    'fuse.smb', 'fuse.cifs',
})
SYSTEM_PREFIXES = ('/bin', '/boot', '/dev', '/etc', '/lib', '/lib64', '/proc', '/root', '/sbin', '/sys', '/usr', '/var')
# The file chooser inside Flatpak returns /run/user/<uid>/doc/<id>/...
# That is the document portal, not a system directory. The host path is in an xattr.
_DOC_PORTAL = re.compile(r'^/run/user/\d+/doc(?:/|$)')
_HOST_PATH_XATTR = 'user.document-portal.host-path'


class StorageError(RuntimeError):
    pass


class MigratePaused(Exception):
    pass


def _config_dir():
    return os.environ.get('AIME_CONFIG_DIR') or os.path.join(
        os.environ.get('XDG_CONFIG_HOME') or os.path.join(os.path.expanduser('~'), '.config'), 'aime')


def _user_config():
    return os.environ.get('XDG_CONFIG_HOME') or os.path.join(os.path.expanduser('~'), '.config')


def _xdg_data():
    return os.environ.get('XDG_DATA_HOME') or os.path.join(os.path.expanduser('~'), '.local', 'share')


def _journal_path():
    return os.path.join(_config_dir(), 'local-ai-migrate.json')


def _read_cfg():
    from .wire import _read
    return _read()


def _write_cfg(c):
    from .wire import _write
    _write(c)


def configured_root():
    """Absolute chosen folder, or '' when AIME should keep the usual locations."""
    root = (_read_cfg().get('localAi') or {}).get('storage') or ''
    if isinstance(root, str) and root.startswith('/'):
        return os.path.abspath(root)
    return ''


def _set_root(path):
    c = _read_cfg()
    tools = c.setdefault('localAi', {})
    if path:
        tools['storage'] = os.path.abspath(path)
    else:
        tools.pop('storage', None)
    _write_cfg(c)


def layout(root):
    root = os.path.abspath(root)
    return {
        'tools': os.path.join(root, 'tools'),
        'ollama': os.path.join(root, 'ollama', 'models'),
        'hf': os.path.join(root, 'huggingface'),
        'venvs': os.path.join(root, 'venvs'),
        'voices': os.path.join(root, 'voices'),
        'containers': os.path.join(root, 'containers'),
    }


def default_sources():
    data = _xdg_data()
    return {
        'tools': os.path.join(data, 'aime', 'tools'),
        'ollama': os.environ.get('OLLAMA_MODELS') or os.path.join(os.path.expanduser('~'), '.ollama', 'models'),
        'hf': os.environ.get('HF_HOME') or os.path.join(os.path.expanduser('~'), '.cache', 'huggingface'),
        'venvs': os.path.join(data, 'aime', 'venvs'),
        'voices': os.path.join(data, 'aime', 'voices'),
        'containers': os.path.join(data, 'aime', 'containers'),
    }


def source_map():
    root = configured_root()
    if root:
        return layout(root)
    j = _load_journal()
    if j and j.get('phase') not in ('done', 'rolled_back', None):
        # Prefer a tree that has already arrived, so a resumed install does not look at a path rename removed.
        out = dict(default_sources())
        for it in j.get('items') or []:
            if it.get('status') in ('renamed', 'verified', 'deleted'):
                out[it['key']] = it['dst']
        return out
    return default_sources()


def tools_path():
    return source_map()['tools']


def ollama_models_path():
    return source_map()['ollama']


def hf_home():
    return source_map()['hf']


def venvs_path():
    return source_map()['venvs']


def container_path():
    return source_map()['containers']


def child_env():
    """Environment for installer subprocesses. Empty when the default locations are in use."""
    root = configured_root()
    if not root:
        return {}
    lay = layout(root)
    return {
        'OLLAMA_MODELS': lay['ollama'],
        'HF_HOME': lay['hf'],
        'HUGGINGFACE_HUB_CACHE': os.path.join(lay['hf'], 'hub'),
        'AIME_TOOLS_DIR': lay['tools'],
        'AIME_VENVS': lay['venvs'],
    }


def inventory():
    return [p for p in source_map().values() if p and os.path.isdir(p)]


def has_downloads():
    for path in inventory():
        try:
            if any(os.scandir(path)):
                return True
        except OSError:
            continue
    return False


def destination_ok(dest, sources):
    dest = os.path.abspath(dest)
    for src in sources:
        if not src:
            continue
        src = os.path.abspath(src)
        if dest == src or dest.startswith(src + os.sep) or src.startswith(dest + os.sep):
            return False
    return True


def _mount_fs(path, mounts):
    best, best_fs = '', ''
    path = os.path.abspath(path)
    for mp, fs in mounts:
        mp = os.path.abspath(mp)
        if path == mp or path.startswith(mp.rstrip('/') + os.sep):
            if len(mp) >= len(best):
                best, best_fs = mp, fs
    return best_fs


def read_mounts():
    rows = []
    try:
        with open('/proc/mounts') as f:
            for line in f:
                parts = line.split()
                if len(parts) >= 3:
                    mp = parts[1].replace('\\040', ' ').replace('\\011', '\t')
                    rows.append((mp, parts[2]))
    except OSError:
        return None
    return rows


def is_document_portal(path):
    return bool(_DOC_PORTAL.match(os.path.abspath(path or '')))


def portal_doc_id(path):
    parts = os.path.abspath(path or '').split(os.sep)
    # ['', 'run', 'user', uid, 'doc', doc_id, ...]
    if len(parts) >= 6 and parts[1] == 'run' and parts[2] == 'user' and parts[4] == 'doc' and parts[3].isdigit() and parts[5]:
        return parts[5]
    return ''


def _clean_host_path(text):
    text = str(text or '').strip().strip('\x00')
    if not text.startswith('/') or '\n' in text or '\x00' in text:
        return ''
    return os.path.abspath(text)


def read_host_path_xattr(path):
    try:
        raw = os.getxattr(path, _HOST_PATH_XATTR)
    except OSError:
        return ''
    return _clean_host_path(raw.decode('utf-8', 'replace'))


def parse_host_paths(text):
    """Host paths from a GetHostPaths reply. Keys are document ids."""
    found = {}
    for doc, raw in re.findall(r"'([A-Za-z0-9._-]+)'\s*:\s*<b'([^']*)'", text or ''):
        try:
            text_path = raw.encode('utf-8').decode('unicode_escape')
        except UnicodeError:
            text_path = raw
        path = _clean_host_path(text_path)
        if path:
            found[doc] = path
    for doc, blob in re.findall(r"'([A-Za-z0-9._-]+)'\s*:\s*\[([^\]]*)\]", text or ''):
        if doc in found:
            continue
        nums = [int(n) for n in re.findall(r'\d+', blob)]
        if nums and all(0 <= n < 256 for n in nums):
            path = _clean_host_path(bytes(nums).decode('utf-8', 'replace'))
            if path:
                found[doc] = path
    return found


def _dbus_host_path(doc_id):
    if not doc_id or not re.fullmatch(r'[A-Za-z0-9._-]+', doc_id):
        return ''
    gdbus = shutil.which('gdbus')
    if not gdbus:
        return ''
    try:
        proc = subprocess.run(
            [gdbus, 'call', '--session',
             '--dest', 'org.freedesktop.portal.Documents',
             '--object-path', '/org/freedesktop/portal/documents',
             '--method', 'org.freedesktop.portal.Documents.GetHostPaths',
             "['%s']" % doc_id],
            capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.TimeoutExpired):
        return ''
    if proc.returncode != 0:
        return ''
    return parse_host_paths(proc.stdout).get(doc_id, '')


def portal_host_path(path, xattr=None, dbus=None):
    """Host folder for a document-portal path, or '' when this is not one or it cannot be resolved."""
    path = os.path.abspath(path or '')
    if not is_document_portal(path):
        return ''
    reader = xattr if xattr is not None else read_host_path_xattr
    host = _clean_host_path(reader(path))
    if host:
        return host
    doc = portal_doc_id(path)
    if not doc:
        return ''
    if dbus is not None:
        return _clean_host_path(dbus(doc))
    return _dbus_host_path(doc)


def storage_path(path, xattr=None, dbus=None):
    """Folder to check and save. A portal path is replaced by its host path when we can read one."""
    path = os.path.abspath(path or '')
    return portal_host_path(path, xattr=xattr, dbus=dbus) or path


def _system_path(path):
    path = os.path.abspath(path or '')
    if path.startswith('/run/media/') or path.startswith('/media/') or path.startswith('/mnt/'):
        return False
    # The document portal lives under /run but it is the folder the user just picked.
    if is_document_portal(path):
        return False
    if path == '/':
        return True
    for prefix in SYSTEM_PREFIXES:
        if path == prefix or path.startswith(prefix + os.sep):
            return True
    # /run itself is system. /run/media and the document portal are handled above.
    if path == '/run' or path.startswith('/run/'):
        return True
    return False


def _can_write(directory):
    probe = os.path.join(directory, '.aime-write-probe')
    try:
        fd = os.open(probe, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        os.unlink(probe)
        return True
    except OSError:
        return False


def validate(path, mounts=None, xattr=None, dbus=None):
    """Decide whether the user can use path. needs_root means the password helper may create it.

    A Flatpak file chooser returns a document-portal path. That is resolved to the
    host folder when the portal exposes it, and it is not treated as a system directory.
    """
    path = storage_path(path, xattr=xattr, dbus=dbus)
    result = {
        'path': path, 'ok': False, 'writable': False, 'local': True,
        'needs_root': False, 'warning': '', 'error': '', 'free_bytes': 0,
    }
    if _system_path(path):
        result['error'] = 'That folder is a system location. Choose a folder you own.'
        return result
    if mounts is None:
        mounts = read_mounts()
    if mounts is None:
        result['warning'] = 'Could not tell whether this folder is on a network drive.'
    else:
        fs = _mount_fs(path, mounts)
        if fs in NETWORK_FS:
            result['local'] = False
            result['error'] = f'Refusing a network drive ({fs}).'
            return result
        if not fs:
            result['warning'] = 'Could not tell whether this folder is on a network drive.'
    parent = path if os.path.isdir(path) else os.path.dirname(path)
    if not os.path.isdir(parent):
        result['error'] = 'That folder does not exist and its parent is missing.'
        return result
    result['free_bytes'] = free_bytes(parent)
    result['writable'] = _can_write(path if os.path.isdir(path) else parent)
    if not result['writable']:
        result['needs_root'] = True
        result['warning'] = (result['warning'] + ' ' if result['warning'] else '') + 'This folder is not writable by you. AIME will ask for your password to create it, then you own it.'
    result['ok'] = True
    return result


def free_bytes(path):
    """Free space on the host drive that will hold these downloads, not the sandbox quota."""
    try:
        from .hardware import disk_free_bytes
        return disk_free_bytes(path)
    except Exception:
        try:
            probe = path if path and os.path.isdir(path) else os.path.dirname(path or '') or '/'
            return shutil.disk_usage(probe).free
        except OSError:
            return 0


def format_bytes(n):
    n = int(n or 0)
    if n >= 1024 ** 3:
        return f'{n / 1024 ** 3:.1f} GB'
    if n >= 1024 ** 2:
        return f'{n / 1024 ** 2:.0f} MB'
    return f'{n} B'


def size_cell(label, size_bytes, free):
    if free is None:
        return label
    text = f'{label}  (free {format_bytes(free)})'
    if size_bytes and size_bytes > free:
        text += ' — not enough free space'
    return text


def _sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def _file_sums(root):
    out = []
    for dirpath, dirs, files in os.walk(root, followlinks=False):
        dirs.sort()
        for name in sorted(files):
            p = os.path.join(dirpath, name)
            if os.path.islink(p) or not os.path.isfile(p):
                continue
            out.append((os.path.relpath(p, root), os.path.getsize(p), _sha(p)))
    return out


def _tree_bytes(path):
    total = 0
    for dirpath, dirs, files in os.walk(path, followlinks=False):
        for name in files:
            p = os.path.join(dirpath, name)
            if os.path.islink(p):
                continue
            try:
                total += os.path.getsize(p)
            except OSError:
                pass
    return total


def _device(path):
    p = path
    while not os.path.exists(p):
        parent = os.path.dirname(p)
        if parent == p:
            break
        p = parent
    return os.stat(p).st_dev


def _same_device(src, dest_root):
    try:
        return _device(src) == _device(dest_root)
    except OSError:
        return False


def _load_journal():
    try:
        with open(_journal_path()) as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def _save_journal(j):
    path = _journal_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.part'
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as f:
        json.dump(j, f, indent=2)
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def _clear_journal():
    try:
        os.remove(_journal_path())
    except OSError:
        pass


def journal_open():
    j = _load_journal()
    return bool(j) and j.get('phase') not in ('done', 'rolled_back', None)


def _env_paths(root):
    lay = layout(root)
    return [
        os.path.join(_user_config(), 'environment.d', 'aime-local-ai.conf'),
        os.path.join(_user_config(), 'systemd', 'user', 'ollama.service.d', 'aime-storage.conf'),
    ], lay


def _env_text(root):
    lay = layout(root)
    body = '\n'.join([
        f'OLLAMA_MODELS={lay["ollama"]}',
        f'HF_HOME={lay["hf"]}',
        f'HUGGINGFACE_HUB_CACHE={os.path.join(lay["hf"], "hub")}',
        f'AIME_TOOLS_DIR={lay["tools"]}',
        f'AIME_VENVS={lay["venvs"]}',
        '',
    ])
    dropin = '\n'.join([
        '[Service]',
        f'Environment=OLLAMA_MODELS={lay["ollama"]}',
        f'Environment=HF_HOME={lay["hf"]}',
        '',
    ])
    return body, dropin


def _write_env(root):
    body, dropin = _env_text(root)
    paths, _lay = _env_paths(root)
    for path, text in zip(paths, (body, dropin)):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w') as f:
            f.write(text)
        os.chmod(path, 0o600)


def _backup_env(journal):
    if journal.get('env_backup') is not None:
        return
    paths, _lay = _env_paths(journal['to_root'])
    recs = []
    for path in paths:
        rec = {'path': path, 'existed': os.path.isfile(path), 'text': ''}
        if rec['existed']:
            try:
                rec['text'] = open(path).read()
            except OSError:
                rec['text'] = ''
        recs.append(rec)
    journal['env_backup'] = recs


def _restore_env(journal):
    for rec in journal.get('env_backup') or []:
        path = rec['path']
        if rec.get('existed'):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'w') as f:
                f.write(rec.get('text') or '')
        else:
            try:
                os.remove(path)
            except OSError:
                pass


def _swap(text, pairs):
    for old, new in pairs:
        if old and old != new:
            text = text.replace(old, new)
    return text


def _rewrite_tree(root, pairs):
    if not os.path.isdir(root):
        return
    pairs = sorted([(a, b) for a, b in pairs if a and a != b], key=lambda p: len(p[0]), reverse=True)
    if not pairs:
        return
    for dirpath, dirs, files in os.walk(root, followlinks=False):
        dirs.sort()
        for name in files:
            p = os.path.join(dirpath, name)
            if os.path.islink(p):
                target = os.readlink(p)
                updated = _swap(target, pairs)
                if updated != target:
                    os.remove(p)
                    os.symlink(updated, p)
                continue
            rewrite = name in ('pyvenv.cfg', 'installed.json') or name.endswith('.desktop') or name.endswith('.json')
            if not rewrite:
                try:
                    with open(p, 'rb') as f:
                        head = f.read(2)
                    rewrite = head == b'#!'
                except OSError:
                    rewrite = False
            if not rewrite:
                continue
            try:
                text = open(p).read()
            except (OSError, UnicodeError):
                continue
            updated = _swap(text, pairs)
            if updated != text:
                with open(p, 'w') as f:
                    f.write(updated)


def _rewrite_desktop_files(pairs):
    apps = os.path.join(os.path.expanduser('~'), '.local', 'share', 'applications')
    if not os.path.isdir(apps):
        return
    for name in os.listdir(apps):
        if not name.startswith('aime-') or not name.endswith('.desktop'):
            continue
        _rewrite_tree(apps, pairs)  # walks the directory; one pass is enough
        return


def _host_argv(cmd):
    if os.environ.get('AIME_FLATPAK') == '1' or os.path.exists('/.flatpak-info'):
        spawn = shutil.which('flatpak-spawn') or '/usr/bin/flatpak-spawn'
        return [spawn, '--host', '--', *cmd]
    return list(cmd)


def _run(cmd, timeout=30):
    import subprocess
    try:
        p = subprocess.run(_host_argv(cmd), capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout or '', p.stderr or ''
    except (OSError, subprocess.TimeoutExpired):
        return 127, '', 'not run'


def _ollama_names():
    try:
        with urllib.request.urlopen('http://127.0.0.1:11434/api/tags', timeout=2) as r:
            data = json.loads(r.read().decode())
        return [m.get('name') for m in data.get('models') or [] if m.get('name')]
    except (OSError, ValueError, TimeoutError):
        return None


class HostServices:
    """Stop and start only the Ollama user service and containers this installer created."""

    def stop(self, log):
        stopped = []
        code, out, _err = _run(['systemctl', '--user', 'is-active', 'ollama'])
        if code == 0 and (out or '').strip() == 'active':
            names = _ollama_names()
            _run(['systemctl', '--user', 'stop', 'ollama'], timeout=60)
            log('Stopped the Ollama user service.')
            stopped.append({'kind': 'user-unit', 'name': 'ollama', 'models': names})
        for engine in ('podman', 'docker'):
            if not shutil.which(engine):
                continue
            code, out, _err = _run([engine, 'ps', '-a', '--format', '{{.Names}}\t{{.Status}}'])
            if code != 0:
                continue
            for line in (out or '').splitlines():
                parts = line.split('\t', 1)
                if len(parts) < 2:
                    continue
                name, status = parts[0].strip(), parts[1]
                if name.startswith('aime-') and status.lower().startswith('up'):
                    _run([engine, 'stop', name], timeout=60)
                    log(f'Stopped container {name}.')
                    stopped.append({'kind': 'container', 'engine': engine, 'name': name})
        return stopped

    def start(self, stopped, log):
        if any(s.get('name') == 'ollama' and s.get('kind') == 'user-unit' for s in stopped):
            _run(['systemctl', '--user', 'daemon-reload'])
            _run(['systemctl', '--user', 'start', 'ollama'], timeout=60)
            log('Started the Ollama user service.')
        for s in stopped:
            if s.get('kind') == 'container':
                _run([s['engine'], 'start', s['name']], timeout=60)
                log(f'Started container {s["name"]}.')

    def confirm(self, stopped, log):
        wanted = None
        for s in stopped:
            if s.get('kind') == 'user-unit' and s.get('name') == 'ollama':
                wanted = s.get('models')
        if wanted is None:
            log('Ollama user service was not running; the file checks are the confirmation.')
            return True
        for _ in range(20):
            names = _ollama_names()
            if names is not None and all(any(w == n or w in n or n in w for n in names) for w in wanted):
                log('Ollama on 127.0.0.1 sees: ' + (', '.join(names) or 'no models') + '.')
                return True
            time.sleep(0.25)
        log('Ollama did not answer on 127.0.0.1:11434.')
        return False


def ensure_runtime(log=None):
    """Point the Ollama user service at the chosen folder. No-op for the default locations."""
    root = configured_root()
    if not root:
        return
    _write_env(root)
    code, out, err = _run(['systemctl', '--user', 'daemon-reload'])
    code2, out2, err2 = _run(['systemctl', '--user', 'try-restart', 'ollama'], timeout=60)
    if log and code2 not in (0, 127):
        log('Ollama user service was not restarted (' + ((err2 or out2 or str(code2))[:200]) + ').')


def _plan(dest, sources, same_fs):
    lay = layout(dest)
    items = []
    for key, src in sources.items():
        if key not in lay or not src or not os.path.exists(src):
            continue
        src = os.path.abspath(src)
        dst = os.path.abspath(lay[key])
        if src == dst:
            continue
        method = 'rename' if (same_fs(src, dest) if same_fs else _same_device(src, dest)) else 'copy'
        items.append({
            'key': key, 'src': src, 'dst': dst, 'method': method,
            'bytes': _tree_bytes(src), 'status': 'pending',
        })
    return items


def _space_need(items):
    need = sum(it['bytes'] for it in items if it['method'] == 'copy')
    if need:
        need += MARGIN
    return need


def _move_item(it, log):
    src, dst = it['src'], it['dst']
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if it['method'] == 'rename':
        if it['status'] == 'pending':
            if os.path.exists(dst):
                raise StorageError(f'destination already exists: {dst}')
            before = _file_sums(src)
            log(f'Moving {it["key"]} by rename (same drive).')
            os.rename(src, dst)
            if _file_sums(dst) != before:
                if not os.path.exists(src):
                    os.rename(dst, src)
                raise StorageError(f'rename verification failed for {it["key"]}')
            it['status'] = 'renamed'
        return
    if it['status'] in ('pending', 'copying'):
        if os.path.exists(dst):
            shutil.rmtree(dst)
        it['status'] = 'copying'
        log(f'Copying {it["key"]}; verifying size and checksum.')
        shutil.copytree(src, dst, symlinks=True)
        it['status'] = 'copied'
    if it['status'] == 'copied':
        if _file_sums(src) != _file_sums(dst):
            raise StorageError(f'checksum mismatch for {it["key"]}')
        it['status'] = 'verified'
        log(f'Verified {it["key"]}.')


def _pairs(items):
    return [(it['src'], it['dst']) for it in items]


def _apply_tree_paths(items):
    pairs = _pairs(items)
    for it in items:
        if os.path.isdir(it['dst']):
            _rewrite_tree(it['dst'], pairs)
    _rewrite_desktop_files(pairs)


def _rollback(j, log, hooks):
    log('Rolling back to the old location.')
    pairs = _pairs(j.get('items') or [])
    swapped = [(b, a) for a, b in pairs]
    for it in reversed(j.get('items') or []):
        src, dst = it['src'], it['dst']
        if it.get('method') == 'rename' and os.path.exists(dst) and not os.path.exists(src):
            if it.get('status') in ('renamed', 'verified', 'deleted'):
                _rewrite_tree(dst, swapped)
            os.makedirs(os.path.dirname(src), exist_ok=True)
            os.rename(dst, src)
        elif it.get('method') == 'copy' and os.path.exists(dst):
            shutil.rmtree(dst)
        it['status'] = 'pending'
    _restore_env(j)
    _set_root(j.get('config_before') or '')
    if j.get('stopped'):
        try:
            hooks.start(j['stopped'], log)
        except Exception as e:
            log(f'Could not restart services during rollback ({e}).')
    j['phase'] = 'rolled_back'
    _clear_journal()


def _continue(j, log, hooks, pause_after):
    if 'stopped' not in j:
        j['stopped'] = hooks.stop(log) or []
        j['phase'] = 'moving'
        _save_journal(j)
    if j.get('phase') == 'moving':
        for it in j['items']:
            if it['status'] in ('verified', 'renamed', 'deleted'):
                continue
            _move_item(it, log)
            _save_journal(j)
            if pause_after == 'verified' and it['status'] in ('verified', 'renamed'):
                raise MigratePaused('move interrupted after verification')
        j['phase'] = 'env'
        _save_journal(j)
    if j.get('phase') == 'env':
        _backup_env(j)
        _apply_tree_paths(j['items'])
        _write_env(j['to_root'])
        log('Updated OLLAMA_MODELS, HF_HOME, virtualenvs, and shortcuts.')
        j['phase'] = 'started'
        _save_journal(j)
    if j.get('phase') == 'started':
        hooks.start(j.get('stopped') or [], log)
        j['phase'] = 'confirmed'
        _save_journal(j)
    if j.get('phase') == 'confirmed':
        if not hooks.confirm(j.get('stopped') or [], log):
            raise StorageError('Rolled back: Ollama did not see the models')
        for it in j['items']:
            if it['method'] == 'copy' and it['status'] == 'verified' and os.path.isdir(it['src']):
                shutil.rmtree(it['src'])
                it['status'] = 'deleted'
                log(f'Removed the old copy of {it["key"]}.')
                _save_journal(j)
        _set_root(j['to_root'])
        j['phase'] = 'done'
        _save_journal(j)
        _clear_journal()
        log(f'Local AI storage is now {j["to_root"]}.')


def migrate(dest, log=None, hooks=None, sources=None, free_bytes=None, same_fs=None, pause_after=None):
    """Move every existing download into dest. One job: no per-item prompts."""
    log = log or (lambda _m: None)
    hooks = hooks or HostServices()
    dest = os.path.abspath(dest)
    if not destination_ok(dest, list((sources or source_map()).values())):
        raise StorageError('Choose a folder that is not inside the current downloads, and does not contain them.')
    items = _plan(dest, sources or source_map(), same_fs)
    log('Checking free space.')
    need = _space_need(items)
    free = free_bytes if free_bytes is not None else globals()['free_bytes'](dest)
    if need > free:
        raise StorageError(f'Not enough free space: need {format_bytes(need)}, free {format_bytes(free)}.')
    if not items:
        adopt(dest, log=log)
        return
    j = {
        'to_root': dest,
        'phase': 'planned',
        'items': items,
        'config_before': configured_root(),
    }
    _save_journal(j)
    try:
        _continue(j, log, hooks, pause_after)
    except MigratePaused:
        raise
    except Exception as e:
        _rollback(j, log, hooks)
        if isinstance(e, StorageError):
            raise
        raise StorageError('Rolled back after a failed move: ' + str(e)) from e


def resume(log=None, hooks=None):
    log = log or (lambda _m: None)
    j = _load_journal()
    if not j or j.get('phase') in ('done', 'rolled_back', None):
        raise StorageError('There is no storage move to resume.')
    log('Resuming the Local AI storage move.')
    hooks = hooks or HostServices()
    try:
        _continue(j, log, hooks, None)
    except MigratePaused:
        raise
    except Exception as e:
        _rollback(j, log, hooks)
        if isinstance(e, StorageError):
            raise
        raise StorageError('Rolled back after a failed move: ' + str(e)) from e


def adopt(dest, log=None):
    """Remember dest and create its folders. Used when there is nothing to move."""
    dest = os.path.abspath(dest)
    os.makedirs(dest, exist_ok=True)
    for path in layout(dest).values():
        os.makedirs(path, exist_ok=True)
    _write_env(dest)
    _set_root(dest)
    if log:
        log(f'Local AI downloads will go to {dest}.')
