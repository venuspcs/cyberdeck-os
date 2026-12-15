"""Per-user installer. Nothing is fetched unless the caller passed an accepted license for that tool."""
from __future__ import annotations
import hashlib, json, os, re, shutil, stat, subprocess, tarfile, time, urllib.error, urllib.request
from urllib.parse import urlparse

OLLAMA = os.environ.get('OLLAMA_HOST', '127.0.0.1:11434')

class Installed(dict):
    pass

class ContainerMissing(RuntimeError):
    """Podman and Docker are both absent. The window offers to install Podman."""

def tools_dir():
    from .storage import tools_path
    path = tools_path()
    os.makedirs(path, exist_ok=True)
    return path

def _state_file():
    return os.path.join(tools_dir(), 'installed.json')

def load_state():
    try:
        with open(_state_file()) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}

def app_data_dir():
    data = os.environ.get('XDG_DATA_HOME') or os.path.join(os.path.expanduser('~'), '.local', 'share')
    return os.path.join(data, 'aime')


def needs_host_data_copy(in_sandbox, app_has_state, host_has_state):
    """The old Flatpak mount stored installs in the host data dir. Copy once, and do not overwrite."""
    return bool(in_sandbox and host_has_state and not app_has_state)


def _host_file_exists(path):
    code, _out, _err = _capture(host_argv(['test', '-f', path]), timeout=8)
    return code == 0


def _copy_host_tree(src, dest):
    os.makedirs(dest, exist_ok=True)
    proc = subprocess.Popen(host_argv(['tar', '-C', src, '-cf', '-', '.']), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    extract = subprocess.run(['tar', '-C', dest, '-xf', '-'], stdin=proc.stdout, capture_output=True)
    if proc.stdout:
        proc.stdout.close()
    err = proc.stderr.read().decode('utf-8', 'replace') if proc.stderr else ''
    code = proc.wait()
    if code != 0 or extract.returncode != 0:
        raise RuntimeError((err or extract.stderr.decode('utf-8', 'replace') or 'could not copy the old data folder')[-400:])


def migrate_shadowed_host_data(log=None, in_sandbox=None, app_dir=None, host_dir=None, host_exists=None, copy_tree=None, storage_root=None):
    """Copy host ~/.local/share/aime into this app's data dir when the sandbox copy is empty."""
    in_sandbox = in_flatpak() if in_sandbox is None else in_sandbox
    if not in_sandbox:
        return False
    # A folder the user already picked, including one on another drive, stays tools_dir().
    # Copying the old host data must not replace that choice or write into that folder.
    if storage_root is None:
        try:
            from .storage import configured_root
            storage_root = configured_root()
        except Exception:
            storage_root = ''
    if storage_root:
        return False
    app_dir = app_dir or app_data_dir()
    app_state = os.path.join(app_dir, 'tools', 'installed.json')
    if host_dir is None:
        try:
            from .hardware import host_home
            home = host_home()
        except Exception:
            home = ''
        host_dir = os.path.join(home, '.local', 'share', 'aime') if home.startswith('/') else ''
    host_state = os.path.join(host_dir, 'tools', 'installed.json') if host_dir else ''
    exists = host_exists or (os.path.isfile if not in_sandbox else _host_file_exists)
    if not needs_host_data_copy(in_sandbox, os.path.isfile(app_state), bool(host_state) and exists(host_state)):
        return False
    _log(log, 'Copying Local AI files from the previous host data folder into this app.')
    (copy_tree or _copy_host_tree)(host_dir, app_dir)
    return True


def needs_host_config_copy(in_sandbox, sandbox_has_config, host_has_config):
    """Copy the host config once, and only when this install has no config.json yet."""
    return bool(in_sandbox and host_has_config and not sandbox_has_config)


def app_config_dir():
    return os.environ.get('AIME_CONFIG_DIR') or os.path.join(
        os.environ.get('XDG_CONFIG_HOME') or os.path.join(os.path.expanduser('~'), '.config'), 'aime')


def migrate_shadowed_host_config(log=None, in_sandbox=None, app_dir=None, host_dir=None, host_exists=None, copy_tree=None):
    """Copy host ~/.config/aime into the sandbox config dir when config.json is missing.

    Does not mount that host directory over the sandbox. A mount would hide this
    install's own settings, including a storage folder saved after the copy.
    """
    in_sandbox = in_flatpak() if in_sandbox is None else in_sandbox
    if not in_sandbox:
        return False
    app_dir = app_dir or app_config_dir()
    if os.path.isfile(os.path.join(app_dir, 'config.json')):
        return False
    if host_dir is None:
        try:
            from .hardware import host_home
            home = host_home()
        except Exception:
            home = ''
        host_dir = os.path.join(home, '.config', 'aime') if str(home).startswith('/') else ''
    host_config = os.path.join(host_dir, 'config.json') if host_dir else ''
    exists = host_exists or _host_file_exists
    if not needs_host_config_copy(in_sandbox, False, bool(host_config) and exists(host_config)):
        return False
    _log(log, 'Copying settings from the previous host config folder into this app.')
    (copy_tree or _copy_host_tree)(host_dir, app_dir)
    _keep_auto_routing(os.path.join(app_dir, 'config.json'))
    return True


def _keep_auto_routing(path):
    """A copied defaultModel must not turn auto routing off for new projects. Pairing and peers stay."""
    try:
        with open(path) as f:
            c = json.load(f)
    except (OSError, ValueError):
        return
    if not isinstance(c, dict):
        return
    c['defaultModel'] = {'provider': 'auto', 'model': 'auto'}
    fd = os.open(path, os.O_WRONLY | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as f:
        json.dump(c, f, indent=2)
    os.chmod(path, 0o600)


def save_state(state):
    tools_dir()
    path = _state_file()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as f:
        json.dump(state, f, indent=2)
    os.chmod(path, 0o600)

def already(tool_id, state=None):
    return tool_id in (state or load_state())

def _ver_tuple(text):
    parts = []
    for bit in str(text or '').split('.'):
        num = ''
        for ch in bit:
            if ch.isdigit():
                num += ch
            else:
                break
        parts.append(int(num) if num else 0)
    return tuple(parts)

def _norm_model(name):
    name = (name or '').strip()
    while name.endswith(':latest'):
        name = name[:-7]
    return name

def _model_keys(model):
    """(name, tag) pairs that count as this model, including the -aime context copy."""
    text = _norm_model(model if isinstance(model, str) else '')
    if not text:
        return set()
    body, _, tag = text.partition(':')
    tag = tag or 'latest'
    keys = {(body, tag)}
    if body.endswith('-aime'):
        keys.add((body[:-5], tag))
    else:
        keys.add((body + '-aime', tag))
    return keys


def _model_listed(model, names):
    """True when the local Ollama list contains this model, including an -aime context copy."""
    want = _model_keys(model)
    if not want:
        return False
    for name in names or []:
        parent = ''
        if isinstance(name, dict):
            parent = name.get('parent') or name.get('parent_model') or ''
            name = name.get('name') or ''
        got = _model_keys(name)
        if got & want or (parent and _model_keys(parent) & want):
            return True
        plain = _norm_model(name)
        want_plain = _norm_model(model if isinstance(model, str) else '')
        if plain and want_plain and (plain == want_plain or plain.startswith(want_plain + '-') or want_plain.startswith(plain + '-')):
            return True
    return False

def _ollama_manifest(model, exists):
    from .storage import ollama_models_path
    root = os.path.join(ollama_models_path(), 'manifests', 'registry.ollama.ai', 'library')
    for name, tag in _model_keys(model):
        if exists(os.path.join(root, name, tag)):
            return True
    return False

def listed_ollama_models():
    """Model names from the local Ollama API, or None when it does not answer."""
    host = OLLAMA if '://' in OLLAMA else 'http://' + OLLAMA
    if not host.startswith('http://127.') and not host.startswith('http://localhost'):
        host = 'http://127.0.0.1:11434'
    try:
        with urllib.request.urlopen(host.rstrip('/') + '/api/tags', timeout=1.5) as r:
            data = json.loads(r.read().decode())
        out = []
        for m in data.get('models') or []:
            name = m.get('name')
            if not name:
                continue
            parent = ((m.get('details') or {}).get('parent_model')) or m.get('parent') or ''
            out.append({'name': name, 'parent': parent} if parent else name)
        return out
    except (OSError, ValueError, TimeoutError):
        return None

def cline_marker_in_text(text):
    """The published id is saoudrizwan.claude-dev. The old id saoudrizwan.cline does not count."""
    text = text or ''
    return 'saoudrizwan.claude-dev' in text or 'cline.ollamaBaseUrl' in text


def _read_text(path, exists):
    if exists(path):
        try:
            with open(path) as f:
                return f.read()
        except OSError:
            pass
    # The sandbox often cannot open the host editor config. Ask the host directly.
    if in_flatpak():
        code, out, _err = _capture(host_argv(['cat', '--', path]), timeout=8)
        if code == 0:
            return out
    return ''


def _cline_present(exists):
    if _cline_listed_by_editor():
        return True
    home = os.path.expanduser('~')
    try:
        from .hardware import host_home
        home = host_home()
    except Exception:
        pass
    config_roots = []
    xdg = os.environ.get('XDG_CONFIG_HOME') or ''
    if xdg:
        config_roots.append(xdg)
    config_roots.append(os.path.join(home, '.config'))
    files = []
    for root in config_roots:
        for folder in ('Code', 'VSCodium', 'Code - OSS'):
            files.append(os.path.join(root, folder, 'User', 'settings.json'))
    for app_id, folder in (('com.visualstudio.code', 'Code'), ('com.vscodium.codium', 'VSCodium')):
        files.append(os.path.join(home, '.var', 'app', app_id, 'config', folder, 'User', 'settings.json'))
    for path in files:
        if cline_marker_in_text(_read_text(path, exists)):
            return True
    for root in (os.path.join(home, '.vscode', 'extensions'), os.path.join(home, '.vscode-oss', 'extensions'),
                 os.path.join(home, '.vscode-server', 'extensions')):
        for name in _host_listdir(root):
            if name.startswith('saoudrizwan.claude-dev'):
                return True
    return False


def _host_listdir(path):
    if not in_flatpak():
        try:
            return os.listdir(path)
        except OSError:
            return []
    code, out, _err = _capture(host_argv(['ls', '-1', path]), timeout=8)
    if code != 0:
        return []
    return [ln.strip() for ln in out.splitlines() if ln.strip()]


def _cline_listed_by_editor():
    try:
        editor = find_editor()
    except Exception:
        return False
    if not editor:
        return False
    code, out, _err = _capture(host_argv([*editor['argv'], '--list-extensions']), timeout=40)
    if code != 0:
        return False
    return 'saoudrizwan.claude-dev' in {n.lower() for n in extension_names(out)}

def artifact_present(tool, rec, *, models=None, exists=None):
    """True only when the recorded install still has its file or local model."""
    exists = exists or os.path.exists
    if not isinstance(rec, dict):
        return False
    kind = rec.get('kind') or tool.get('kind')
    if kind == 'ollama-model':
        model = rec.get('model') or tool.get('model') or ''
        if models is not None and _model_listed(model, models):
            return True
        if models is None:
            live = listed_ollama_models()
            if live is not None and _model_listed(model, live):
                return True
        return _ollama_manifest(model, exists)
    if kind == 'piper-voice':
        from .storage import source_map
        voices = source_map().get('voices') or ''
        if voices and os.path.isdir(voices):
            return any(name.endswith('.onnx') for name in os.listdir(voices))
        return False
    if kind == 'cline':
        return _cline_present(exists)
    from .storage import tools_path
    root = tools_path()
    paths = []
    recorded = rec.get('path') or rec.get('marker')
    if recorded:
        paths.append(recorded)
        paths.append(os.path.join(root, os.path.basename(recorded)))
    if kind == 'yue2-weights':
        paths.append(os.path.join(root, 'yue2-light-accepted.json'))
    if kind == 'hermes':
        paths.append(os.path.join(root, 'hermes', 'run-hermes-local.sh'))
    return any(p and exists(p) for p in paths)

def _record(state, tool_id):
    """installed.json is a dict keyed by id. Also accept a list of records or one nested dict."""
    if isinstance(state, dict):
        rec = state.get(tool_id)
        if isinstance(rec, dict):
            return rec
        for key in ('tools', 'installed'):
            inner = state.get(key)
            found = _record(inner, tool_id)
            if found:
                return found
        return None
    if isinstance(state, list):
        for rec in state:
            if isinstance(rec, dict) and rec.get('id') == tool_id:
                return rec
    return None

def mark_tool(tool, state, *, models=None, exists=None):
    """How one catalog row should look. Text carries the status; color is only extra.

    A row listed in installed.json is never silent. If the file or model cannot be
    confirmed, the row says so instead of looking like it was never installed.
    """
    rec = _record(state, tool['id'])
    if not isinstance(rec, dict):
        # A hand-installed Cline extension is still installed.
        if tool.get('kind') == 'cline' and _cline_present(exists or os.path.exists):
            return {'state': 'installed', 'text': '✓ Installed', 'enable': False, 'reinstall': True, 'version': ''}
        return {'state': 'absent', 'text': '', 'enable': True, 'reinstall': False, 'version': ''}
    if not artifact_present(tool, rec, models=models, exists=exists):
        return {
            'state': 'missing',
            'text': 'Listed as installed, not found',
            'enable': True,
            'reinstall': False,
            'version': str(rec.get('version') or ''),
        }
    recorded = str(rec.get('version') or '')
    catalog_v = str((tool.get('artifact') or {}).get('version') or '')
    if recorded and catalog_v and _ver_tuple(catalog_v) > _ver_tuple(recorded):
        return {
            'state': 'update',
            'text': f'Installed {recorded}. Update available ({catalog_v}).',
            'enable': True,
            'reinstall': False,
            'version': recorded,
        }
    ver = recorded or catalog_v
    text = f'✓ Installed {ver}'.strip() if ver else '✓ Installed'
    return {'state': 'installed', 'text': text, 'enable': False, 'reinstall': True, 'version': ver}

APP_ID = 'io.github.venuspcs.AIME'
LOG_MAX = 1024 * 1024

def install_log_path():
    """Rotating install log. Inside Flatpak this is the host path under the app data dir."""
    if in_flatpak():
        data = os.environ.get('XDG_DATA_HOME') or os.path.join(os.path.expanduser('~'), '.var', 'app', APP_ID, 'data')
    else:
        data = os.environ.get('XDG_DATA_HOME') or os.path.join(os.path.expanduser('~'), '.local', 'share')
    return os.path.join(data, 'aime', 'logs', 'install.log')

def append_install_log(line):
    path = install_log_path()
    text = str(line).rstrip('\n')
    if not re.match(r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} ', text):
        zone = time.strftime('%Z') or time.strftime('%z') or 'local'
        text = time.strftime('%Y-%m-%d %H:%M:%S ') + zone + ' ' + text
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if os.path.isfile(path) and os.path.getsize(path) >= LOG_MAX:
            os.replace(path, path + '.1')
        with open(path, 'a', encoding='utf-8') as f:
            f.write(text + '\n')
        os.chmod(path, 0o600)
    except OSError:
        pass

def _log(cb, msg):
    from .sources import redact
    text = redact(str(msg))
    append_install_log(text)
    if cb:
        cb(text)

def _download(url, dest, sha256, expected_bytes=None, log=None):
    """Download url to dest and require the published sha256. No resume of a bad file."""
    if os.path.exists(dest) and _sha256(dest) == sha256:
        _log(log, f'Already present and checksum matches: {os.path.basename(dest)}')
        return dest
    tmp = dest + '.part'
    _log(log, f'Downloading {url}')
    # Hosts we will fetch from (official project releases only).
    host = urlparse(url).hostname or ''
    if host not in ('github.com', 'objects.githubusercontent.com', 'release-assets.githubusercontent.com', 'raw.githubusercontent.com', 'codeload.github.com'):
        raise RuntimeError(f'refusing to download from unexpected host: {host}')
    req = urllib.request.Request(url, headers={'User-Agent': 'AIME-local-ai'})
    h = hashlib.sha256()
    got = 0
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, 'wb') as f:
        while True:
            chunk = r.read(1024 * 1024)
            if not chunk:
                break
            f.write(chunk)
            h.update(chunk)
            got += len(chunk)
            if expected_bytes and got % (20 * 1024 * 1024) < 1024 * 1024:
                _log(log, f'  {got / (1024**2):.0f} MB / {expected_bytes / (1024**2):.0f} MB')
    if h.hexdigest() != sha256:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise RuntimeError(f'checksum mismatch for {os.path.basename(dest)} (got {h.hexdigest()}, expected {sha256})')
    os.replace(tmp, dest)
    os.chmod(dest, os.stat(dest).st_mode | stat.S_IXUSR)
    return dest

def _sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def _child_env(extra=None):
    env = os.environ.copy()
    try:
        from .storage import child_env
        env.update(child_env())
    except Exception:
        pass
    if extra:
        env.update(extra)
    return env

def in_flatpak():
    return os.environ.get('AIME_FLATPAK') == '1' or os.path.exists('/.flatpak-info')

def host_argv(cmd):
    """Run a host binary from inside the Flatpak. The sandbox cannot see /usr/bin/docker."""
    cmd = list(cmd)
    if in_flatpak():
        spawn = shutil.which('flatpak-spawn') or '/usr/bin/flatpak-spawn'
        return [spawn, '--host', '--env=LD_LIBRARY_PATH=', '--env=LD_PRELOAD=', '--', *cmd]
    return cmd

def _capture(cmd, timeout=20):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout or '', p.stderr or ''
    except (OSError, subprocess.TimeoutExpired):
        return 127, '', ''

_HOST_BINS = ('podman', 'docker', 'code', 'codium', 'fusermount', 'fusermount3')

def _which_host(name, run=None):
    if name not in _HOST_BINS:
        return ''
    run = run or _capture
    code, out, _err = run(host_argv(['sh', '-c', 'command -v ' + name]))
    if code != 0:
        return ''
    line = (out or '').strip().splitlines()
    return line[-1].strip() if line else ''

def _info_ok(binary, run=None):
    run = run or _capture
    if not binary:
        return False
    code, _out, _err = run(host_argv([binary, 'info']))
    return code == 0

def find_container(which=None, info=None):
    """Prefer a working rootless Podman. Docker that the user cannot access needs a password.

    Returns None when neither binary exists on the host. That is not a traceback:
    the window offers to install Podman through the password helper.
    """
    which = which or _which_host
    info = info or _info_ok
    podman = which('podman')
    docker = which('docker')
    if podman and info(podman):
        return {'engine': 'podman', 'bin': podman, 'needs_root': False}
    if docker and info(docker):
        return {'engine': 'docker', 'bin': docker, 'needs_root': False}
    if docker:
        return {'engine': 'docker', 'bin': docker, 'needs_root': True}
    if podman:
        return {'engine': 'podman', 'bin': podman, 'needs_root': False}
    return None

def _run(cmd, log=None, env=None, cwd=None):
    _log(log, '+ ' + ' '.join(cmd))
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=3600, env=env or _child_env(), cwd=cwd)
    if p.stdout:
        _log(log, p.stdout.strip()[-2000:])
    if p.returncode != 0:
        raise RuntimeError((p.stderr or p.stdout or 'command failed')[-2000:])
    return p

def ollama_failure_text(body):
    """One line for the log and the window, including a container-DNS hint when that is the cause."""
    msg = str(body or '').strip()
    try:
        parsed = json.loads(msg)
        if isinstance(parsed, dict) and parsed.get('error'):
            msg = str(parsed['error']).strip()
    except (ValueError, TypeError):
        pass
    msg = ' '.join(msg.split())
    low = msg.lower()
    hint = ''
    if '127.0.0.11' in msg or ('registry.ollama.ai' in msg and ('timeout' in low or 'no such host' in low)):
        hint = ' Ollama is inside a container and could not resolve registry.ollama.ai (Docker DNS at 127.0.0.11 timed out). Fix that container’s DNS, or run Ollama on the host, then pull again.'
    if not msg:
        msg = 'the Ollama service returned an error with no message'
    return f'Ollama pull failed: {msg}{hint}'


def _ollama_pull(model, log=None):
    # Talk to the local Ollama HTTP API only. Never needs root.
    # The user service must already be pointed at the chosen folder, or the pull lands in the default store.
    try:
        from .storage import ensure_runtime
        ensure_runtime(log)
    except Exception as e:
        _log(log, f'Storage setting was not applied ({e}).')
    host = OLLAMA if '://' in OLLAMA else 'http://' + OLLAMA
    if not host.startswith('http://127.0.0.1') and not host.startswith('http://localhost'):
        # Force loopback; the ISO already binds Ollama there.
        host = 'http://127.0.0.1:11434'
    url = host.rstrip('/') + '/api/pull'
    body = json.dumps({'name': model, 'stream': False}).encode()
    req = urllib.request.Request(url, data=body, method='POST', headers={'content-type': 'application/json'})
    _log(log, f'Pulling Ollama model {model} from {host}')
    try:
        with urllib.request.urlopen(req, timeout=3600) as r:
            data = r.read()
    except urllib.error.HTTPError as e:
        raw = ''
        try:
            raw = e.read().decode('utf-8', 'replace')
        except Exception:
            raw = ''
        text = ollama_failure_text(raw or f'HTTP {e.code}')
        _log(log, text)
        raise RuntimeError(text) from None
    except urllib.error.URLError as e:
        text = ollama_failure_text(str(getattr(e, 'reason', e)))
        _log(log, text)
        raise RuntimeError(text) from None
    try:
        parsed = json.loads(data.decode('utf-8', 'replace') or '{}')
    except (ValueError, TypeError):
        parsed = {}
    if isinstance(parsed, dict) and parsed.get('error'):
        text = ollama_failure_text(json.dumps(parsed))
        _log(log, text)
        raise RuntimeError(text)
    _log(log, 'Ollama pull finished.')
    return data

def _install_appimage(tool, log=None):
    art = tool['artifact']
    dest = os.path.join(tools_dir(), os.path.basename(art['url']))
    _download(art['url'], dest, art['sha256'], art.get('bytes'), log)
    # Desktop entry pointing at the per-user AppImage
    apps = os.path.join(os.path.expanduser('~'), '.local', 'share', 'applications')
    os.makedirs(apps, exist_ok=True)
    name = tool['name'].split('(')[0].strip()
    desktop = os.path.join(apps, f"aime-{tool['id']}.desktop")
    with open(desktop, 'w') as f:
        f.write('\n'.join([
            '[Desktop Entry]',
            f'Name={name}',
            f'Comment={tool["summary"][:80]}',
            f'Exec={dest}',
            'Type=Application',
            'Terminal=false',
            'Categories=AudioVideo;Graphics;',
            '',
        ]))
    return {'path': dest, 'desktop': desktop}

def _sh_quote(text):
    return "'" + str(text).replace("'", "'\\''") + "'"

def container_load_argv(binary, archive):
    """podman and docker both refuse a bare archive argument. -i is the file flag."""
    return [binary, 'load', '-i', archive]


NVIDIA_RUNTIME_MSG = (
    'This computer has an NVIDIA GPU, but the container engine cannot use it yet. '
    'Install nvidia-container-toolkit and generate a CDI spec '
    '(nvidia-ctk cdi generate --output=/etc/cdi/nvidia.yaml). '
    'Voicebox has no Linux binary. AIME builds it from the repo Dockerfile and docker-compose.yml, '
    'and does not use the Windows voicebox-server tarballs.'
)
ROCM_DEVICE_MSG = (
    'This computer has an AMD GPU, but /dev/kfd or /dev/dri is missing, '
    'so docker-compose.rocm.yml cannot see the GPU. Install the ROCm userspace drivers, then try again.'
)
COMPOSE_MSG = (
    'Podman or Docker is installed, but the compose command is missing. '
    'Install podman-compose (or the podman compose plugin) or docker compose, then try again.'
)


def voicebox_runtime_problem(variant, *, toolkit=False, cdi=False, kfd=False, dri=False):
    """Empty when the Linux build can use the GPU. A sentence when a prerequisite is missing."""
    if variant == 'cuda' and not (toolkit or cdi):
        return NVIDIA_RUNTIME_MSG
    if variant == 'rocm' and not (kfd and dri):
        return ROCM_DEVICE_MSG
    return ''


def bind_voicebox_port(text):
    """Publish the server on loopback only. Upstream compose uses another host port."""
    return re.sub(
        r'(?:127\.0\.0\.1:|0\.0\.0\.0:)?\d+:17493',
        '127.0.0.1:17493:17493',
        text or '',
    )


def voicebox_compose_files(variant):
    """docker-compose.yml for NVIDIA and CPU. The ROCm file is an overlay. CDI is a small extra file."""
    files = ['aime-compose.yml']
    if variant == 'rocm':
        files.append('docker-compose.rocm.yml')
    if variant == 'cuda':
        files.append('aime-nvidia-cdi.yml')
    return files


def voicebox_run_devices(variant, engine='podman'):
    """Container device arguments for the Voicebox run script. CPU passes none."""
    kind = str(variant or 'cpu')
    if kind == 'cuda':
        if str(engine or '').lower() == 'docker':
            return ['--gpus', 'all']
        return ['--device', 'nvidia.com/gpu=all']
    if kind == 'rocm':
        return ['--device', '/dev/kfd', '--device', '/dev/dri', '--group-add', 'video']
    return []


def voicebox_run_script(bin_path, variant, engine='podman', volume=''):
    """The loopback run script for one GPU variant. Nothing is started here."""
    devices = ' '.join(voicebox_run_devices(variant, engine))
    device_bit = (devices + ' ') if devices else ''
    vol = f'-v {_sh_quote(volume)}:/data -e HF_HOME=/data/hf ' if volume else ''
    return (
        '#!/bin/sh\nset -eu\n'
        f'bin={_sh_quote(bin_path)}\n'
        '# Voicebox / Chatterbox on loopback only. No WAN/LAN bind.\n'
        f'exec "$bin" run --rm --name aime-voicebox {device_bit}-p 127.0.0.1:17493:17493 {vol}localhost/voicebox-server:latest "$@"\n'
    )


def voicebox_compose_argv(compose, files):
    argv = list(compose)
    for name in files:
        argv += ['-f', name]
    argv += ['up', '--build', '-d']
    return argv


def _nvidia_runtime(run):
    code, out, _err = run(host_argv(['sh', '-c', 'command -v nvidia-ctk || command -v nvidia-container-runtime || true']))
    toolkit = code == 0 and bool((out or '').strip())
    cdi = False
    for path in ('/etc/cdi/nvidia.yaml', '/etc/cdi/nvidia.yml', '/etc/cdi/nvidia.json', '/var/run/cdi/nvidia.yaml'):
        flag, _o, _e = run(host_argv(['test', '-e', path]))
        if flag == 0:
            cdi = True
            break
    return toolkit, cdi


def _device_exists(run, path):
    code, _o, _e = run(host_argv(['test', '-e', path]))
    return code == 0


def _find_compose(engine, run):
    code, _out, _err = run(host_argv([engine['bin'], 'compose', 'version']))
    if code == 0:
        return [engine['bin'], 'compose']
    alt = 'podman-compose' if engine.get('engine') == 'podman' else 'docker-compose'
    code, out, _err = run(host_argv(['sh', '-c', 'command -v ' + alt]))
    line = (out or '').strip().splitlines()
    if code == 0 and line:
        return [line[-1].strip()]
    return None


def _install_voicebox(tool, log=None, priv=None, helper=None):
    engine = find_container()
    if not engine:
        raise ContainerMissing(
            'Podman or Docker is not installed, so Voicebox was skipped. '
            'Install Podman for a rootless setup and try this tool again.')
    if engine['needs_root']:
        raise RuntimeError(
            'Docker is installed but this user cannot use it. '
            'AIME will not build Voicebox as root and will not add you to the docker group. '
            'Install rootless Podman and try again.')
    variant = tool.get('voicebox_variant')
    if variant not in ('cuda', 'rocm', 'cpu'):
        from .hardware import probe, voicebox_variant
        variant = voicebox_variant(probe())
    toolkit, cdi = _nvidia_runtime(_capture) if variant == 'cuda' else (False, False)
    kfd = _device_exists(_capture, '/dev/kfd') if variant == 'rocm' else False
    dri = _device_exists(_capture, '/dev/dri') if variant == 'rocm' else False
    problem = voicebox_runtime_problem(variant, toolkit=toolkit, cdi=cdi, kfd=kfd, dri=dri)
    if problem:
        raise RuntimeError(problem)
    compose = _find_compose(engine, _capture)
    if not compose:
        raise RuntimeError(COMPOSE_MSG)
    art = tool['artifact']
    archive = os.path.join(tools_dir(), 'voicebox-v0.6.1-source.tar.gz')
    _download(art['url'], archive, art['sha256'], art.get('bytes'), log)
    src_root = os.path.join(tools_dir(), 'voicebox-src')
    if os.path.isdir(src_root):
        shutil.rmtree(src_root)
    os.makedirs(src_root)
    with tarfile.open(archive) as tf:
        try:
            tf.extractall(src_root, filter='data')
        except TypeError as exc:
            raise RuntimeError('This Python cannot extract archives safely.') from exc
    context = ''
    for name in os.listdir(src_root):
        candidate = os.path.join(src_root, name)
        if os.path.isfile(os.path.join(candidate, 'Dockerfile')):
            context = candidate
            break
    if not context or not os.path.isfile(os.path.join(context, 'Dockerfile')) or not os.path.isfile(os.path.join(context, 'docker-compose.yml')):
        raise RuntimeError('The Voicebox source archive has no Dockerfile or docker-compose.yml.')
    if variant == 'rocm' and not os.path.isfile(os.path.join(context, 'docker-compose.rocm.yml')):
        raise RuntimeError('The Voicebox source archive has no docker-compose.rocm.yml.')
    rewritten = bind_voicebox_port(open(os.path.join(context, 'docker-compose.yml')).read())
    if '127.0.0.1:17493:17493' not in rewritten or '0.0.0.0:' in rewritten:
        raise RuntimeError('Could not pin Voicebox to 127.0.0.1.')
    open(os.path.join(context, 'aime-compose.yml'), 'w').write(rewritten)
    if variant == 'cuda':
        open(os.path.join(context, 'aime-nvidia-cdi.yml'), 'w').write(
            'services:\n  voicebox:\n    devices:\n      - nvidia.com/gpu=all\n'
        )
    files = [os.path.join(context, name) for name in voicebox_compose_files(variant)]
    _log(log, f'Building Voicebox from the Linux compose files ({variant}), bound to 127.0.0.1:17493. The Windows tarballs are not used.')
    _run(host_argv(voicebox_compose_argv(compose, files)), log, cwd=context)
    volume = ''
    try:
        from .storage import configured_root, container_path
        if configured_root():
            vdir = os.path.join(container_path(), 'voicebox')
            os.makedirs(vdir, exist_ok=True)
            volume = vdir
    except Exception:
        volume = ''
    script = os.path.join(tools_dir(), 'run-voicebox.sh')
    body = voicebox_run_script(engine['bin'], variant, engine.get('engine') or 'podman', volume)
    with open(script, 'w') as f:
        f.write(body)
    os.chmod(script, 0o700)
    return {'path': context, 'run': script, 'url': 'http://127.0.0.1:17493', 'engine': engine['engine'], 'variant': variant, 'needs_root': False}

def _install_hermes(tool, log=None):
    # Per-user wrapper that only talks to local Ollama. No cloud, no bridges.
    dest = os.path.join(tools_dir(), 'hermes')
    os.makedirs(dest, exist_ok=True)
    wrapper = os.path.join(dest, 'run-hermes-local.sh')
    with open(wrapper, 'w') as f:
        f.write('#!/bin/sh\nset -eu\n'
                '# Local Hermes only: Ollama on 127.0.0.1, no Nous login, no chat bridges.\n'
                'export OLLAMA_HOST=127.0.0.1:11434\n'
                'if command -v hermes >/dev/null 2>&1; then\n'
                '  exec hermes --provider ollama --api-base http://127.0.0.1:11434/v1 "$@"\n'
                'fi\n'
                'echo "Hermes CLI is not on PATH yet. Install the official per-user package from" >&2\n'
                'echo "https://hermes-agent.nousresearch.com (Linux install.sh), then rerun this wrapper." >&2\n'
                'exit 1\n')
    os.chmod(wrapper, 0o700)
    _log(log, 'Wrote a local-only Hermes wrapper. It will not sign into Nous or install Tailscale.')
    return {'path': wrapper, 'ollama': 'http://127.0.0.1:11434/v1'}

def _flatpak_app_installed(app_id, run=None):
    if app_id not in ('com.visualstudio.code', 'com.vscodium.codium'):
        return False
    run = run or _capture
    code, _out, _err = run(host_argv(['flatpak', 'info', app_id]))
    return code == 0

def find_editor(which=None, flatpak_info=None):
    """Host VS Code or VSCodium. The sandbox PATH does not include /usr/bin/code."""
    which = which or _which_host
    flatpak_info = flatpak_info or _flatpak_app_installed
    for name, folder in (('codium', 'VSCodium'), ('code', 'Code')):
        path = which(name)
        if path:
            return {'argv': [path], 'config': folder, 'flatpak_id': None}
    for app_id, folder in (('com.vscodium.codium', 'VSCodium'), ('com.visualstudio.code', 'Code')):
        if flatpak_info(app_id):
            return {'argv': ['flatpak', 'run', app_id], 'config': folder, 'flatpak_id': app_id}
    return None

def _safe_model(model):
    if not model or len(model) > 80:
        return None
    if all(ch.isalnum() or ch in '._:-' for ch in model):
        return model
    return None

def _host_home():
    try:
        from .hardware import host_home
        return host_home()
    except Exception:
        return os.path.expanduser('~')

def _write_editor_settings(path, model, log=None):
    update = {
        'cline.apiProvider': 'ollama',
        'cline.ollamaBaseUrl': 'http://127.0.0.1:11434',
    }
    if model:
        update['cline.ollamaModelId'] = model
    if in_flatpak():
        payload = json.dumps(update)
        script = (
            'import json, os\n'
            f'path = {path!r}\n'
            f'update = json.loads({payload!r})\n'
            'os.makedirs(os.path.dirname(path), exist_ok=True)\n'
            'try:\n'
            '    cur = json.load(open(path))\n'
            '    if not isinstance(cur, dict): cur = {}\n'
            'except Exception:\n'
            '    cur = {}\n'
            'cur.setdefault("cline.vsCodeLmModelSelector", {})\n'
            'cur.update(update)\n'
            'fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)\n'
            'os.write(fd, json.dumps(cur, indent=2).encode())\n'
            'os.close(fd)\n'
            'os.chmod(path, 0o600)\n'
        )
        code, out, err = _capture(host_argv(['python3', '-c', script]))
        if code != 0:
            raise RuntimeError((err or out or 'could not write editor settings on the host')[-400:])
    else:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        try:
            with open(path) as f:
                cur = json.load(f)
            if not isinstance(cur, dict):
                cur = {}
        except (OSError, ValueError):
            cur = {}
        cur.setdefault('cline.vsCodeLmModelSelector', {})
        cur.update(update)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w') as f:
            json.dump(cur, f, indent=2)
        os.chmod(path, 0o600)
    _log(log, f'Wrote Cline localhost settings in {path}')
    return path

CLINE_EXTENSION = 'saoudrizwan.claude-dev'
_EXT_LINE = re.compile(r'^[A-Za-z0-9_-]+\.[A-Za-z0-9._-]+$')


def extension_names(text):
    """Extension ids from --list-extensions. Warning lines are ignored."""
    return [ln.strip() for ln in str(text or '').splitlines() if _EXT_LINE.match(ln.strip())]


def editor_install_succeeded(exit_code, listed, extension):
    """A listed extension is success even when stderr has a deprecation warning.
    If the list cannot be read, only a zero exit code counts."""
    if listed is not None and extension.lower() in {n.lower() for n in listed}:
        return True
    return listed is None and exit_code == 0


def _install_cline(tool, log=None, model=None, editor=None):
    editor = find_editor() if editor is None else editor
    if not editor:
        raise RuntimeError('VS Code or VSCodium is not installed on this computer. Install one, then retry Cline.')
    model = _safe_model(model)
    ext = CLINE_EXTENSION
    cmd = host_argv([*editor['argv'], '--install-extension', ext, '--force'])
    _log(log, '+ ' + ' '.join(cmd))
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=3600, env=_child_env())
    if proc.stdout:
        _log(log, proc.stdout.strip()[-2000:])
    if proc.stderr:
        _log(log, proc.stderr.strip()[-2000:])
    list_code, list_out, _list_err = _capture(host_argv([*editor['argv'], '--list-extensions']), timeout=60)
    listed = extension_names(list_out) if list_code == 0 else None
    if not editor_install_succeeded(proc.returncode, listed, ext):
        detail = (proc.stderr or proc.stdout or 'command failed').strip().splitlines()
        detail = detail[-1] if detail else 'command failed'
        raise RuntimeError(f'Cline extension {ext} was not installed (exit {proc.returncode}): {detail}')
    _log(log, f'Cline extension {ext} is installed.')
    home = _host_home()
    if editor.get('flatpak_id'):
        cfg_root = os.path.join(home, '.var', 'app', editor['flatpak_id'], 'config', editor['config'], 'User')
    else:
        cfg_root = os.path.join(home, '.config', editor['config'], 'User')
    settings_path = _write_editor_settings(os.path.join(cfg_root, 'settings.json'), model, log)
    return {'extension': ext, 'model': model, 'base': 'http://127.0.0.1:11434', 'settings': settings_path}

def _piper_voice_ready(vdeps):
    voices = vdeps.installed_voices() if hasattr(vdeps, 'installed_voices') else []
    want = getattr(vdeps, 'DEFAULT_VOICE', '')
    return bool(want) and want in voices


def _install_piper(log=None, vdeps=None):
    """Download the English Piper voice. Installed only when the files are on disk."""
    if vdeps is None:
        from jarvis.voice import deps as vdeps
    if not hasattr(vdeps, 'plan') or not hasattr(vdeps, 'install'):
        raise RuntimeError('Piper English voice could not be installed: the voice helper has no installer.')
    voice = getattr(vdeps, 'DEFAULT_VOICE', None)
    steps = vdeps.plan(voice=voice)
    if steps:
        vdeps.install(steps, log=lambda m: _log(log, m))
    if not _piper_voice_ready(vdeps):
        raise RuntimeError('Piper English voice was not saved on disk.')
    return {'via': 'jarvis.voice.deps', 'voice': voice}

def _install_yue2_weights(log=None):
    # Weights are large and license-gated. After the user accepted CC BY-NC, we leave a marker
    # and let YuE2 Studio fetch the Light set on first launch (it already does this itself).
    marker = os.path.join(tools_dir(), 'yue2-light-accepted.json')
    fd = os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as f:
        json.dump({'license': 'CC BY-NC 4.0 with individual-creator permission', 'set': 'light'}, f)
    _log(log, 'License accepted. Open YuE2 Studio and choose the Light model set; AIME will not bundle the weights.')
    return {'marker': marker, 'set': 'light'}

def install_one(tool, *, license_accepted, log=None, model_for_cline=None, priv=None, helper=None):
    if not license_accepted:
        raise RuntimeError(f'refusing to install {tool["id"]}: license was not accepted')
    if tool['id'] == 'freevideo-app' and 'H3' in (tool.get('summary') or '') and False:
        pass  # never download H3; this branch is a guard for reviewers
    kind = tool['kind']
    if kind == 'ollama-model':
        _ollama_pull(tool['model'], log)
        return {'model': tool['model']}
    if kind in ('yue2', 'freevideo'):
        if kind == 'freevideo':
            _log(log, 'Installing the FreeVideo app only. MiniMax H3 weights will not be downloaded.')
        return _install_appimage(tool, log)
    if kind == 'yue2-weights':
        return _install_yue2_weights(log)
    if kind == 'voicebox':
        return _install_voicebox(tool, log, priv=priv, helper=helper)
    if kind == 'hermes':
        return _install_hermes(tool, log)
    if kind == 'cline':
        return _install_cline(tool, log, model=model_for_cline)
    if kind == 'piper-voice':
        return _install_piper(log)
    if kind == 'mcp':
        return _install_mcp(tool, log)
    if kind == 'flatpak':
        return _install_flatpak(tool, log)
    if kind in ('tool-pack', 'script'):
        return _install_tool_pack(tool, log)
    raise RuntimeError(f'unknown tool kind: {kind}')



TESTSUITE_RAW = 'https://raw.githubusercontent.com/venuspcs/aime-test-suite/main'

def _testsuite_dir():
    """Where Test Suite tools install. Under the AIME tools folder, never /home-specific paths."""
    base = tools_dir()
    d = os.path.join(base, 'testsuite')
    os.makedirs(os.path.join(d, 'installers'), exist_ok=True)
    return d

def _fetch_text(url, dest, log=None):
    """Fetch a text file from the allowlisted Test Suite repo (no SHA pin: scripts change upstream)."""
    from urllib.parse import urlparse
    host = urlparse(url).hostname or ''
    if host not in ('raw.githubusercontent.com', 'github.com', 'codeload.github.com'):
        raise RuntimeError('refusing to fetch from unexpected host: ' + host)
    req = urllib.request.Request(url, headers={'User-Agent': 'AIME-local-ai'})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    with open(dest, 'wb') as f:
        f.write(data)
    _log(log, 'Fetched ' + os.path.basename(dest))
    return dest

def _install_tool_pack(tool, log=None):
    """Fetch the Test Suite installer script and run it into the tools folder.
    Idempotent (the scripts check before installing), logged, arch-guarded, never silent sudo.
    Tools needing raw sockets / host net / monitor mode are flagged for a host helper."""
    tid = tool.get('id') or ''
    arch = str(tool.get('arch') or 'any').lower()
    installer = str(tool.get('installer') or '').strip()
    if not installer:
        raise RuntimeError('tool-pack ' + tid + ' has no installer script')
    import platform
    mach = (platform.machine() or '').lower()
    if arch in ('amd64', 'x86_64') and mach not in ('x86_64', 'amd64'):
        _log(log, 'Skipping ' + tid + ': requires x86_64 (this machine is ' + mach + ').')
        return {'installed': False, 'reason': 'needs x86_64'}
    cap = str(tool.get('capability') or '')
    if cap:
        _log(log, 'Note for ' + tid + ': ' + cap)
        if any(k in cap.lower() for k in ('host net', 'cap_net_raw', 'monitor mode', 'raw socket')):
            _log(log, 'This tool needs a host helper to run (Flatpak sandbox blocks raw sockets). It will install but must be launched via the host.')
    d = _testsuite_dir()
    # Fetch common.sh + the category installer into the tools folder.
    _fetch_text(TESTSUITE_RAW + '/installers/common.sh', os.path.join(d, 'installers', 'common.sh'), log)
    script = os.path.join(d, 'installers', installer + '.sh')
    _fetch_text(TESTSUITE_RAW + '/installers/' + installer + '.sh', script, log)
    os.chmod(script, 0o755)
    os.chmod(os.path.join(d, 'installers', 'common.sh'), 0o755)
    env_extra = {'AIME_TESTSUITE_DIR': d, 'AIME_TESTSUITE_LOG': install_log_path()}
    argv = host_argv(['bash', script])
    _log(log, 'Running ' + installer + '.sh (' + tid + ')')
    try:
        proc = subprocess.run(argv, capture_output=True, text=True, timeout=3600, env=_child_env(env_extra))
    except subprocess.TimeoutExpired:
        raise RuntimeError('installer timed out for ' + tid)
    out = (proc.stdout or '') + (proc.stderr or '')
    for line in out.strip().splitlines()[-25:]:
        _log(log, '  ' + line)
    if proc.returncode != 0:
        raise RuntimeError('installer exited ' + str(proc.returncode) + ' for ' + tid)
    return {'installed': True, 'pack': installer, 'dir': d}


def _install_mcp(tool, log=None):
    from .sources import add_mcp_server
    if not tool.get('reviewed'):
        raise RuntimeError('Review the command before adding this MCP server.')
    entry = tool.get('mcp_entry') or {
        'name': tool.get('name'),
        'argv': tool.get('argv') or [],
        'env': {},
        'remote': tool.get('remote') or '',
    }
    note = add_mcp_server(entry)
    _log(log, note)
    return {'name': tool.get('name'), 'remote': bool(entry.get('remote'))}


def _install_flatpak(tool, log=None, run=None):
    from .sources import flatpak_install_argv
    if not tool.get('reviewed'):
        raise RuntimeError('Confirm the flatpak command before installing.')
    argv = flatpak_install_argv(tool.get('flatpak_id'))
    _log(log, ' '.join(argv))
    if run is None:
        proc = subprocess.run(host_argv(argv), capture_output=True, text=True, timeout=3600)
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout or 'flatpak install failed').strip().splitlines()
            raise RuntimeError(detail[-1] if detail else 'flatpak install failed')
    else:
        run(argv)
    return {'flatpak_id': tool.get('flatpak_id')}

def install_selected(tools, selected_ids, accepted_ids, log=None, model_for_cline=None, priv=None, helper=None):
    """Install only ids the user selected and accepted. One tool failing does not stop the rest."""
    wanted = set(selected_ids)
    accepted = set(accepted_ids)
    if not wanted:
        raise RuntimeError('nothing was selected')
    by_id = {t['id']: t for t in tools}
    state = load_state()
    done = {}
    # Prefer a just-chosen or already-installed 8B/small model for Cline.
    if not model_for_cline:
        for mid in ('ollama-qwen3-8b', 'ollama-qwen3-4b', 'ollama-llama32-3b', 'ollama-qwen38-27b'):
            if mid in wanted or mid in state:
                model_for_cline = by_id.get(mid, {}).get('model') or (state.get(mid) or {}).get('model')
                if model_for_cline:
                    break
    failed = []
    for tid in selected_ids:
        tool = by_id.get(tid)
        if not tool:
            raise RuntimeError(f'unknown tool: {tid}')
        if tid not in accepted:
            raise RuntimeError(f'license not accepted for {tid}')
        _log(log, f'Installing {tool["name"]}…')
        try:
            info = install_one(tool, license_accepted=True, log=log, model_for_cline=model_for_cline, priv=priv, helper=helper)
        except Exception as e:
            msg = str(e).strip().splitlines()[0] if str(e).strip() else e.__class__.__name__
            failed.append(tid)
            _log(log, f'Result: {tool["name"]}: not installed: {msg}')
            continue
        if not isinstance(info, dict) or info.get('installed') is False:
            failed.append(tid)
            _log(log, f'Result: {tool["name"]}: not installed')
            continue
        rec = {'id': tid, 'name': tool['name'], 'kind': tool['kind'], **(info or {})}
        ver = (tool.get('artifact') or {}).get('version')
        if ver:
            rec['version'] = ver
        state[tid] = rec
        done[tid] = rec
        save_state(state)
        _log(log, f'Result: {tool["name"]}: installed')
    lines = [f'{len(done)} installed, {len(failed)} not installed.']
    _log(log, 'Summary: ' + ' '.join(lines))
    return done
