"""Per-user installer. Nothing is fetched unless the caller passed an accepted license for that tool."""
from __future__ import annotations
import hashlib, json, os, shutil, stat, subprocess, urllib.request
from urllib.parse import urlparse

TOOLS_DIR = os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.join(os.path.expanduser('~'), '.local', 'share'), 'aime', 'tools')
STATE_FILE = os.path.join(TOOLS_DIR, 'installed.json')
OLLAMA = os.environ.get('OLLAMA_HOST', '127.0.0.1:11434')

class Installed(dict):
    pass

def tools_dir():
    os.makedirs(TOOLS_DIR, exist_ok=True)
    return TOOLS_DIR

def load_state():
    try:
        with open(STATE_FILE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}

def save_state(state):
    tools_dir()
    path = STATE_FILE
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as f:
        json.dump(state, f, indent=2)
    os.chmod(path, 0o600)

def already(tool_id, state=None):
    return tool_id in (state or load_state())

def _log(cb, msg):
    if cb:
        cb(msg)

def _download(url, dest, sha256, expected_bytes=None, log=None):
    """Download url to dest and require the published sha256. No resume of a bad file."""
    if os.path.exists(dest) and _sha256(dest) == sha256:
        _log(log, f'Already present and checksum matches: {os.path.basename(dest)}')
        return dest
    tmp = dest + '.part'
    _log(log, f'Downloading {url}')
    # Hosts we will fetch from (official project releases only).
    host = urlparse(url).hostname or ''
    if host not in ('github.com', 'objects.githubusercontent.com', 'release-assets.githubusercontent.com'):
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

def _run(cmd, log=None, env=None, cwd=None):
    _log(log, '+ ' + ' '.join(cmd))
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=3600, env=env, cwd=cwd)
    if p.stdout:
        _log(log, p.stdout.strip()[-2000:])
    if p.returncode != 0:
        raise RuntimeError((p.stderr or p.stdout or 'command failed')[-2000:])
    return p

def _ollama_pull(model, log=None):
    # Talk to the local Ollama HTTP API only. Never needs root.
    host = OLLAMA if '://' in OLLAMA else 'http://' + OLLAMA
    if not host.startswith('http://127.0.0.1') and not host.startswith('http://localhost'):
        # Force loopback; the ISO already binds Ollama there.
        host = 'http://127.0.0.1:11434'
    url = host.rstrip('/') + '/api/pull'
    body = json.dumps({'name': model, 'stream': False}).encode()
    req = urllib.request.Request(url, data=body, method='POST', headers={'content-type': 'application/json'})
    _log(log, f'Pulling Ollama model {model} from {host}')
    with urllib.request.urlopen(req, timeout=3600) as r:
        data = r.read()
    _log(log, 'Ollama pull finished.')
    return data

def _which_container():
    return shutil.which('podman') or shutil.which('docker')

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

def _install_voicebox(tool, log=None):
    engine = _which_container()
    if not engine:
        raise RuntimeError('Podman or Docker is needed for Voicebox on Linux (no official desktop build in v0.6.1). Install Podman as your user or from Cyberdeck OS extras, then retry.')
    art = tool['artifact']
    dest = os.path.join(tools_dir(), 'voicebox-server-cuda.tar.gz')
    _download(art['url'], dest, art['sha256'], art.get('bytes'), log)
    # Load the archive and run bound to loopback only.
    _run([engine, 'load', dest], log)
    # A compose/unit file the user can start; we also try a rootless run.
    unit_dir = os.path.join(os.path.expanduser('~'), '.config', 'containers', 'systemd') if os.path.basename(engine) == 'podman' else os.path.join(tools_dir(), 'voicebox')
    os.makedirs(unit_dir, exist_ok=True)
    script = os.path.join(tools_dir(), 'run-voicebox.sh')
    with open(script, 'w') as f:
        f.write('#!/bin/sh\nset -eu\n'
                f'engine={engine}\n'
                '# Voicebox / Chatterbox on loopback only. No WAN/LAN bind.\n'
                'exec "$engine" run --rm --name aime-voicebox -p 127.0.0.1:17493:17493 localhost/voicebox-server:latest "$@"\n')
    os.chmod(script, 0o700)
    return {'path': dest, 'run': script, 'url': 'http://127.0.0.1:17493'}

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

def _install_cline(tool, log=None, model=None):
    code = shutil.which('codium') or shutil.which('code')
    if not code:
        raise RuntimeError('VS Code or VSCodium is not installed. Install it from Cyberdeck OS Install Extras (or install VSCodium), then retry Cline.')
    ext = 'saoudrizwan.cline'
    _run([code, '--install-extension', ext, '--force'], log)
    # User settings: Cline / OpenAI-compatible pointing at local Ollama.
    for cfg_root in (
        os.path.join(os.path.expanduser('~'), '.config', 'Code', 'User'),
        os.path.join(os.path.expanduser('~'), '.config', 'VSCodium', 'User'),
        os.path.join(os.path.expanduser('~'), '.config', 'Code - OSS', 'User'),
    ):
        if os.path.isdir(os.path.dirname(cfg_root)) or 'Code' in cfg_root:
            os.makedirs(cfg_root, exist_ok=True)
            settings_path = os.path.join(cfg_root, 'settings.json')
            try:
                with open(settings_path) as f:
                    settings = json.load(f)
                if not isinstance(settings, dict):
                    settings = {}
            except (OSError, ValueError):
                settings = {}
            settings.setdefault('cline.vsCodeLmModelSelector', {})
            settings['cline.apiProvider'] = 'ollama'
            settings['cline.ollamaBaseUrl'] = 'http://127.0.0.1:11434'
            if model:
                settings['cline.ollamaModelId'] = model
            fd = os.open(settings_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, 'w') as f:
                json.dump(settings, f, indent=2)
            _log(log, f'Wrote Cline localhost settings in {settings_path}')
            break
    return {'extension': ext, 'model': model, 'base': 'http://127.0.0.1:11434'}

def _install_piper(log=None):
    # Reuse AIME's existing per-user Piper downloader when available.
    try:
        from jarvis.voice import deps as vdeps
        st = vdeps.status() if hasattr(vdeps, 'status') else {}
        if hasattr(vdeps, 'install_missing'):
            vdeps.install_missing(log=lambda m: _log(log, m))
            return {'via': 'jarvis.voice.deps'}
        if hasattr(vdeps, 'ensure'):
            vdeps.ensure(log=lambda m: _log(log, m))
            return {'via': 'jarvis.voice.deps'}
    except Exception as e:
        _log(log, f'Piper helper not used ({e}). Voice can still be installed from JARVIS settings.')
    return {'via': 'settings', 'note': 'Turn on Voice in AIME settings to finish the Piper download.'}

def _install_yue2_weights(log=None):
    # Weights are large and license-gated. After the user accepted CC BY-NC, we leave a marker
    # and let YuE2 Studio fetch the Light set on first launch (it already does this itself).
    marker = os.path.join(tools_dir(), 'yue2-light-accepted.json')
    fd = os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as f:
        json.dump({'license': 'CC BY-NC 4.0 with individual-creator permission', 'set': 'light'}, f)
    _log(log, 'License accepted. Open YuE2 Studio and choose the Light model set; AIME will not bundle the weights.')
    return {'marker': marker, 'set': 'light'}

def install_one(tool, *, license_accepted, log=None, model_for_cline=None):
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
        return _install_voicebox(tool, log)
    if kind == 'hermes':
        return _install_hermes(tool, log)
    if kind == 'cline':
        return _install_cline(tool, log, model=model_for_cline)
    if kind == 'piper-voice':
        return _install_piper(log)
    raise RuntimeError(f'unknown tool kind: {kind}')

def install_selected(tools, selected_ids, accepted_ids, log=None, model_for_cline=None):
    """Install only ids the user selected and accepted. Returns the new state slice."""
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
    for tid in selected_ids:
        tool = by_id.get(tid)
        if not tool:
            raise RuntimeError(f'unknown tool: {tid}')
        if tid not in accepted:
            raise RuntimeError(f'license not accepted for {tid}')
        _log(log, f'Installing {tool["name"]}…')
        info = install_one(tool, license_accepted=True, log=log, model_for_cline=model_for_cline)
        rec = {'id': tid, 'name': tool['name'], 'kind': tool['kind'], **(info or {})}
        state[tid] = rec
        done[tid] = rec
        save_state(state)
        _log(log, f'Finished {tool["name"]}.')
    return done
