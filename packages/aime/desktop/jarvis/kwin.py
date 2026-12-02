"""Best-effort window placement/keep-above on KDE Wayland (clients cannot position themselves there). Uses KWin's scripting API over D-Bus as the user."""
import os, shutil, subprocess, tempfile, itertools

_n = itertools.count(1)


def shared_dir(sub='aime-kwin'):
    """A folder the host sees at the same path. Inside Flatpak only $XDG_RUNTIME_DIR/app/$FLATPAK_ID is shared with the host."""
    rt = os.environ.get('XDG_RUNTIME_DIR') or tempfile.gettempdir(); fid = os.environ.get('FLATPAK_ID')
    d = os.path.join(rt, 'app', fid, sub) if fid else os.path.join(rt, sub)
    os.makedirs(d, mode=0o700, exist_ok=True); return d


last_error = ''


def _flatpak():
    return os.environ.get('AIME_FLATPAK') == '1' or os.path.exists('/.flatpak-info')


def qdbus():
    """qdbus6 is preferred. Inside Flatpak only the /app/bin host shim counts, so a runtime qdbus is never used."""
    if _flatpak():
        for directory in os.environ.get('PATH', '').split(':'):
            if not directory or directory.startswith('/usr'): continue
            for name in ('qdbus6', 'qdbus'):
                path = os.path.join(directory, name)
                if os.path.isfile(path) and os.access(path, os.X_OK): return path
        return None
    return shutil.which('qdbus6') or shutil.which('qdbus')


_host_state = None


def host_qdbus(spawn=None):
    """'ok', 'missing' (host has neither qdbus6 nor qdbus), or 'unreachable' (this sandbox cannot call the host)."""
    global _host_state
    cache = spawn is None
    if cache and _host_state is not None: return _host_state
    if cache:
        spawn = '/app/bin/flatpak-spawn' if os.path.exists('/app/bin/flatpak-spawn') else (shutil.which('flatpak-spawn') or '')
    if not spawn:
        if cache: _host_state = 'unreachable'
        return 'unreachable'
    try:
        r = subprocess.run([spawn, '--host', 'sh', '-c', 'command -v qdbus6 >/dev/null || command -v qdbus >/dev/null'], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        if cache: _host_state = 'unreachable'
        return 'unreachable'
    state = 'ok' if r.returncode == 0 else ('unreachable' if (r.stderr or '').strip() else 'missing')
    if cache: _host_state = state
    return state


def block_reason(session=None, platform=None, qdbus_path=None, blocked=None, host=None):
    """Why hotkeys will not be registered. Empty string means try. X11 and Wayland both use KWin's script bus.
    Scripts are loaded over D-Bus from the shared runtime directory. They are not written under ~/.local/share/kwin/scripts."""
    if blocked if blocked is not None else os.environ.get('AIME_NO_KWIN') == '1': return 'hotkeys disabled'
    sess = (session if session is not None else os.environ.get('XDG_SESSION_TYPE') or '').lower()
    if sess not in ('x11', 'wayland'): return f'not a Plasma session ({sess or "unset"})'
    if qdbus_path is None: qdbus_path = qdbus()
    if not qdbus_path: return 'sandbox cannot reach host' if _flatpak() else 'host has no qdbus6'
    if platform == 'offscreen': return 'offscreen test'
    if _flatpak():
        state = host if host is not None else host_qdbus()
        if state == 'missing': return 'host has no qdbus6'
        if state == 'unreachable': return 'sandbox cannot reach host'
    return ''


def available():
    global last_error
    platform = None
    try:
        from PyQt6.QtGui import QGuiApplication
        app = QGuiApplication.instance()
        if app is not None: platform = app.platformName()
    except Exception: pass
    last_error = block_reason(platform=platform)
    return last_error == ''


def _run(js):
    if not available(): return False
    name = f'aime-{os.getpid()}-{next(_n)}'
    with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, dir=shared_dir()) as f: f.write(js); path = f.name
    try:
        q = qdbus()
        sid = subprocess.run([q, 'org.kde.KWin', '/Scripting', 'org.kde.kwin.Scripting.loadScript', path, name], capture_output=True, text=True, timeout=5).stdout.strip()
        subprocess.run([q, 'org.kde.KWin', f'/Scripting/Script{sid}', 'org.kde.kwin.Script.run'], capture_output=True, timeout=5)
        subprocess.run([q, 'org.kde.KWin', '/Scripting', 'org.kde.kwin.Scripting.unloadScript', name], capture_output=True, timeout=5)
        return True
    except Exception: return False
    finally:
        try: os.unlink(path)
        except OSError: pass


_FOR = 'var l = workspace.windowList ? workspace.windowList() : workspace.clientList(); for (var i = 0; i < l.length; i++) { var w = l[i]; if (w.caption === %r) { %s } }'


def keep_above(caption, on):
    return _run(_FOR % (caption, f'w.keepAbove = {"true" if on else "false"};'))


ABOVE_SCRIPT = 'aime-mini-keep-above'


def pin_above(caption, on):
    """Keep-above that survives timing: KWin often maps a Qt window only after showEvent, so a one-shot script finds nothing.
    While on, a small script stays loaded in KWin (as the user, AIME's own script name) and pins the window whenever it appears;
    off unloads it and releases the window. Qt's WindowStaysOnTopHint alone is ignored by KWin on Wayland."""
    if not available(): return False
    if not on:
        unload_script(ABOVE_SCRIPT); return keep_above(caption, False)
    js = ('function aimePin(w) { if (w && w.caption === %r) w.keepAbove = true; }\n'
          'function aimeWatch(w) { aimePin(w); if (w && w.captionChanged) w.captionChanged.connect(function () { aimePin(w); }); }\n'
          'var l = workspace.windowList ? workspace.windowList() : workspace.clientList(); for (var i = 0; i < l.length; i++) aimeWatch(l[i]);\n'
          'if (workspace.windowAdded) workspace.windowAdded.connect(aimeWatch); else workspace.clientAdded.connect(aimeWatch);\n'
          # another keep-above window (some apps pin themselves) wins inside the same layer when it is activated: re-raise ours, without focusing it
          'function aimeRaise() { var l = workspace.windowList ? workspace.windowList() : workspace.clientList(); for (var i = 0; i < l.length; i++) { var w = l[i];'
          ' if (w.caption === %r) { w.keepAbove = true; if (!w.minimized && workspace.raiseWindow) workspace.raiseWindow(w); } } }\n'
          'if (workspace.windowActivated) workspace.windowActivated.connect(function (a) { if (!a || a.caption !== %r) aimeRaise(); });\n'
          'aimeRaise();\n') % (caption, caption, caption)
    return load_script(ABOVE_SCRIPT, js)


def place(caption, x, y, w, h):
    return _run(_FOR % (caption, f'w.frameGeometry = Qt.rect({int(x)}, {int(y)}, {int(w)}, {int(h)});'))


def load_script(name, js):
    """Load a script into KWin and keep it loaded (e.g. global hotkeys). Replaces an older copy with the same name.
    The file lives in the Flatpak runtime directory the host can already read. No KWin script package is installed."""
    global last_error
    if not available(): return False
    q = qdbus()
    d = shared_dir()
    path = os.path.join(d, name + '.js'); open(path, 'w').write(js)
    try:
        subprocess.run([q, 'org.kde.KWin', '/Scripting', 'org.kde.kwin.Scripting.unloadScript', name], capture_output=True, text=True, timeout=5)
        loaded = subprocess.run([q, 'org.kde.KWin', '/Scripting', 'org.kde.kwin.Scripting.loadScript', path, name], capture_output=True, text=True, timeout=5)
        sid = (loaded.stdout or '').strip()
        if loaded.returncode != 0 or sid in ('', '-1'):
            last_error = ((loaded.stderr or loaded.stdout or 'KWin rejected the script').strip()[:240] or 'KWin rejected the script')
            return False
        ran = subprocess.run([q, 'org.kde.KWin', f'/Scripting/Script{sid}', 'org.kde.kwin.Script.run'], capture_output=True, text=True, timeout=5)
        if ran.returncode != 0:
            last_error = ((ran.stderr or ran.stdout or 'KWin did not run the script').strip()[:240])
            return False
        return True
    except Exception as e:
        last_error = str(e)[:240]
        return False


def unload_script(name):
    if available():
        q = qdbus()
        try: subprocess.run([q, 'org.kde.KWin', '/Scripting', 'org.kde.kwin.Scripting.unloadScript', name], capture_output=True, timeout=5)
        except Exception: pass


def activate(caption):
    """Give a window of ours the keyboard focus. Only ever called straight after the user pressed a hotkey that asked for it."""
    return _run(_FOR % (caption, 'workspace.activeWindow = w;'))
