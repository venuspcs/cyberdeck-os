#!/usr/bin/env python3
"""AIME desktop app (PyQt6, native window, no browser). Talks to the local aime.service on 127.0.0.1:8765.

Security policy: this app runs as your user and never as root. The only privileged action it can perform is running ONE command
you explicitly approved, through an interactive pkexec prompt. By default the password is asked every time and nothing is cached.
An opt-in Settings switch can remember the password in RAM only, with a timer, and only for AIME install/update/repair via the
allowlisted helper. Chat, the coding agent, and agent root dialogs never use a remembered password."""
import atexit, json, os, re, shlex, shutil, signal, socket, subprocess, sys, threading, time, urllib.request, urllib.error
from idle_poll import poll_fingerprint, poll_interval_ms, poll_is_active, model_name, apply_still_delta, apply_chat_delta, finish_chat_text, read_chat_delta, go_message, model_from_choice, pairing_label, busy_count
from peerstatus import address_rejected, lockout_message, move_prompt, peer_target_error, probe_message, same_name_warning, save_anyway_prompt
from promptgate import allow_prompt, append_audit, note_root_requests, purpose_for_helper, purpose_for_request
from PyQt6.QtCore import QEvent, QObject, QThread, QTimer, Qt, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QAction, QFont, QIcon, QPixmap, QTextCursor
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from disclose import wrap_box
from sectionresize import VerticalSection, scroll_vertical
from PyQt6.QtWidgets import (QApplication, QFileDialog, QGroupBox, QScrollArea, QSizePolicy, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QFrame, QHBoxLayout,
                             QHeaderView, QInputDialog, QLabel, QLineEdit, QListWidget, QMainWindow, QMessageBox, QPlainTextEdit, QPushButton,
                             QSpinBox, QSplitter, QSystemTrayIcon, QMenu, QTableWidget, QTableWidgetItem, QTabWidget, QTextBrowser, QVBoxLayout, QWidget)

APP_ID = 'io.github.venuspcs.AIME'
API = os.environ.get('AIME_URL', 'http://127.0.0.1:8765').rstrip('/')
HERE = os.path.dirname(os.path.abspath(__file__))
def state_path():
    from userdata import data_dir
    return os.path.join(data_dir(), 'gui-state.json')
def config_dir():
    base = os.environ.get('AIME_CONFIG_DIR') or os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.join(os.path.expanduser('~'), '.config'), 'aime')
    return base
CONFIG = os.path.join(config_dir(), 'config.json')
def in_flatpak():
    return os.path.exists('/.flatpak-info') or os.environ.get('AIME_FLATPAK') == '1'
AUTO = '🧭 auto (router picks per task)'
PAGE_KEYS = ['chat', 'about', 'bots', 'hardware', 'jobs', 'library', 'tools', 'peers', 'projects', 'settings']   # 2.0: Home, then A-Z by label   # normal tab order; JARVIS Mode adds Models and Memory


# ---------------------------------------------------------------- plumbing
def open_external(url):
    """Open a link with xdg-open so Flatpak uses the OpenURI portal. No network request is made here."""
    subprocess.Popen(['xdg-open', url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def session_token():
    from localapi import session_token as read_token
    return read_token()


def api_headers(confirm=False):
    from localapi import auth_headers
    headers = auth_headers({'content-type': 'application/json'})
    if confirm:
        headers['x-aime-confirmed'] = 'yes'
    return headers


def http(method, path, body=None, timeout=5, confirm=False):
    from localapi import request_json
    return request_json(method, API + path, None if body is None else body, api_headers(confirm), timeout)


class Dispatcher(QObject):          # run callbacks on the GUI thread
    call = pyqtSignal(object)

    def __init__(self):
        super().__init__(); self.call.connect(self.run)

    @pyqtSlot(object)
    def run(self, fn): fn()


DISP = None


def bg(fn, cb=None):
    def work():
        try: res, err = fn(), None
        except Exception as e: res, err = None, e
        if cb: DISP.call.emit(lambda: cb(res, err))
    threading.Thread(target=work, daemon=True).start()


class ChatStream(QThread):
    delta = pyqtSignal(str)
    thought = pyqtSignal(str)
    finished_ok = pyqtSignal(str)

    def __init__(self, model, text, voice=False, history=None):
        super().__init__()
        self.model, self.text, self.voice = model, text, voice
        self.history = history or []
        self.shown_model = ''
        self.saw_content = False
        self.saw_thinking = False
        self.reason = ''

    def run(self):
        err = ''
        try:
            messages = list(self.history)
            if not messages or messages[-1].get('role') != 'user' or messages[-1].get('content') != self.text:
                messages.append({'role': 'user', 'content': self.text})
            body = json.dumps({'model': self.model, 'stream': True, 'messages': messages, **({'aime_voice': True} if self.voice else {})}).encode()
            req = urllib.request.Request(API + '/v1/chat/completions', data=body, headers=api_headers())
            with urllib.request.urlopen(req, timeout=120) as r:
                for raw in r:
                    line = raw.decode('utf-8', 'replace').strip()
                    if not line.startswith('data:'): continue
                    data = line[5:].strip()
                    if data == '[DONE]': break
                    try: event = json.loads(data)
                    except Exception: continue
                    kind, piece, model = read_chat_delta(event)
                    if model and not str(model).startswith('aime-agent'):
                        self.shown_model = str(model).split('/')[-1]
                    if kind == 'thinking' and piece:
                        self.saw_thinking = True
                        label = (self.shown_model + ': thinking…') if self.shown_model else 'thinking…'
                        self.thought.emit(label)
                    elif kind == 'content' and piece:
                        self.saw_content = True
                        if not self.shown_model:
                            found = re.search(r'\*\*([^*]+)\*\*', piece)
                            if found: self.shown_model = found.group(1).split('/')[-1]
                        self.delta.emit(piece)
        except urllib.error.HTTPError as e:
            self.reason = f'HTTP {e.code}'
            err = self.reason
        except TimeoutError:
            self.reason = 'timed out'
            err = self.reason
        except Exception as e:
            msg = str(e)
            low = msg.lower()
            if 'timed out' in low or 'timeout' in low: self.reason = 'timed out'
            elif 'cancel' in low: self.reason = 'cancelled'
            else: self.reason = msg or 'the stream ended with no answer'
            err = self.reason
        self.finished_ok.emit(err)


def _start_backend():
    if in_flatpak():
        log = open(os.path.join(os.environ.get('XDG_STATE_HOME') or os.path.join(os.path.expanduser('~'), '.local', 'state'), 'aime.log'), 'ab')
        subprocess.Popen(['node', '/app/lib/aime/src/server.mjs'], stdout=log, stderr=log, start_new_session=True)
        return
    subprocess.run(['systemctl', '--user', 'start', 'aime'], capture_output=True)


def jarvis_default_on(cfg):
    """Jarvis is on unless this computer's config explicitly turned it off."""
    block = cfg.get('jarvis') if isinstance(cfg, dict) else None
    if not isinstance(block, dict) or 'enabled' not in block:
        return True
    return bool(block.get('enabled'))


def ensure_service():
    # After a Flatpak update the previous server keeps the port. A 401 means that old server is still there.
    if in_flatpak() or os.environ.get('AIME_BUILD'):
        try:
            import service_build
            import urllib.error
            port = int(os.environ.get('AIME_PORT', '8765'))
            def fetch():
                try:
                    return http('GET', '/api/status', timeout=2)
                except urllib.error.HTTPError as err:
                    raise service_build.StatusFailure(err.code)
            def stop():
                service_build.stop_stale_on_port(port)
            note = service_build.host_port_conflict(port)
            if note:
                service_build.write_port_warning(note)
                return False
            service_build.ensure_matching_backend(
                service_build.local_build(), fetch, stop, _start_backend,
                sleep=lambda _s: None, listening=lambda: service_build.port_open(port))
            return service_build.wait_until_ready(fetch, service_build.local_build(), tries=20, sleep=lambda _s: time.sleep(0.25))
        except Exception:
            pass
    try: http('GET', '/api/status', timeout=2); return True
    except Exception: pass
    if in_flatpak(): return False
    subprocess.run(['systemctl', '--user', 'start', 'aime'], capture_output=True)
    for _ in range(20):
        time.sleep(0.5)
        try: http('GET', '/api/status', timeout=2); return True
        except Exception: pass
    return False


HELPER = '/usr/libexec/aime/aime-priv'
HELPER_VERBS = frozenset({'update-flatpak', 'repair-flatpak', 'install-prereqs', 'prepare-storage', 'container', 'setup-zram', 'install-ollama'})

def helper_argv(argv):
    """True only for the allowlisted AIME install/update/repair helper. Anything else is rejected."""
    if not argv:
        return False
    path = os.path.abspath(argv[0])
    if path != os.path.abspath(HELPER):
        return False
    return len(argv) >= 2 and argv[1] in HELPER_VERBS

def helper_present():
    """The host helper is shipped by the Cyberdeck OS image. If it is missing, never use a stored password."""
    if in_flatpak():
        try:
            p = subprocess.run(['flatpak-spawn', '--host', 'test', '-x', HELPER], capture_output=True, timeout=10)
            return p.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False
    return os.path.isfile(HELPER) and os.access(HELPER, os.X_OK)

def confirm_purpose(purpose):
    """Show the feature, the exact action, and the reason before any password dialog."""
    box = QMessageBox()
    box.setIcon(QMessageBox.Icon.Warning)
    box.setWindowTitle('AIME — ' + str(purpose.get('feature') or 'Confirm'))
    box.setText('<b>%s</b><br><br>Action: <code>%s</code><br><br>%s' % (
        purpose.get('feature') or '',
        str(purpose.get('action') or '').replace('<', '&lt;'),
        purpose.get('why') or '',
    ))
    box.setInformativeText('Continue only if you want the system password dialog for this action. Cancel does not ask for a password.')
    box.setStandardButtons(QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel)
    box.setDefaultButton(QMessageBox.StandardButton.Cancel)
    box.button(QMessageBox.StandardButton.Ok).setText('Continue to password prompt')
    return box.exec() == QMessageBox.StandardButton.Ok


def run_privileged(argv, *, allow_remembered=False, user_action=False, purpose=None, confirmed=False):
    """Ask for a password only after a direct user action, and only for a named action."""
    if not allow_prompt(user_action, purpose):
        append_audit('blocked', (purpose or {}).get('feature') or 'unknown', ' '.join(map(str, argv)), 'No direct user action.', 'denied')
        return 126, 'AIME does not ask for a password unless you asked for this step.'
    if not confirmed and not confirm_purpose(purpose):
        append_audit(purpose.get('source') or 'user', purpose['feature'], purpose['action'], purpose['why'], 'denied')
        return 126, 'Cancelled before the password prompt.'
    # One approved command. A remembered password is only for the allowlisted helper,
    # and only after the same user action and the same named prompt.
    import privsession
    from trustexe import clear_sudo_timestamp_argv, flatpak_host_argv, remembered_sudo_argv, zero_buffer
    if allow_remembered and helper_argv(argv) and helper_present():
        secret = privsession.take_for_helper()
        if secret is not None:
            payload = bytearray(secret)
            payload.extend(b'\n')
            # /usr/bin/sudo -S reads the password from stdin. -k ignores any
            # cached ticket, and -K removes the ticket this command creates.
            sudo_cmd = remembered_sudo_argv(argv, HELPER)
            drop_cmd = clear_sudo_timestamp_argv()
            try:
                if in_flatpak():
                    sudo_cmd = flatpak_host_argv(sudo_cmd)
                    drop_cmd = flatpak_host_argv(drop_cmd)
                p = subprocess.run(sudo_cmd, input=bytes(payload), capture_output=True, timeout=300)
                out = (p.stdout or b'') + (p.stderr or b'')
                code = p.returncode
                outcome = 'denied' if code in (126, 127) else 'approved'
                if purpose.get('source') != 'agent':
                    append_audit(purpose.get('source') or 'user', purpose['feature'], purpose['action'], purpose['why'], outcome)
                return code, out.decode('utf-8', 'replace')[-1500:]
            finally:
                zero_buffer(secret)
                zero_buffer(payload)
                try:
                    subprocess.run(drop_cmd, capture_output=True, timeout=10)
                except Exception:
                    pass
    cmd = [os.environ.get('AIME_APPROVED_ROOT', '/app/libexec/aime/approved-root'), *argv] if in_flatpak() else ['/usr/bin/pkexec', *argv]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    code, out = p.returncode, (p.stdout + p.stderr)[-1500:]
    outcome = 'denied' if code in (126, 127) else 'approved'
    if purpose.get('source') != 'agent':
        append_audit(purpose.get('source') or 'user', purpose['feature'], purpose['action'], purpose['why'], outcome)
    return code, out


def agent_roots():
    """The projects folder, which an agent job can write. A root command may not name a file in it."""
    try: root = read_cfg().get('projectsRoot')
    except Exception: root = None
    return [root or os.path.expanduser('~/AIME-Projects')]


def root_check(req):
    """(argv, '') for a filed sudo/pkexec request that may be offered, or (None, why it can only be denied)."""
    from trustexe import check_root_argv
    if req.get('tool') in ('su', 'doas', 'sudoedit'): return None, 'This request uses a tool AIME will not run.'
    return check_root_argv(req.get('argv') or [], shutil.which, agent_roots())


def root_argv(req):
    """Turn a filed sudo/pkexec request into an absolute argv; None if it uses options we will not interpret or the program is not a system binary."""
    return root_check(req)[0]


def dev_tree():
    """True only in a git checkout of the source. Test hooks are ignored in any installed copy,
    including the Flatpak (/app) and install.sh (~/.local/opt/aime)."""
    here = os.path.dirname(os.path.realpath(__file__))
    if here.startswith(('/app/', '/usr/', '/opt/')):
        return False
    return os.path.isdir(os.path.join(here, '..', '..', '..', '.git'))


def read_cfg():
    if not os.path.exists(CONFIG): return {}
    with open(CONFIG) as f: return json.load(f)


def write_cfg(c):
    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    fd = os.open(CONFIG, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as f: json.dump(c, f, indent=2)
    os.chmod(CONFIG, 0o600)


def load_state():
    try:
        from userdata import migrate_legacy
        migrate_legacy()
    except Exception:
        pass
    try:
        with open(state_path()) as f: return json.load(f)
    except Exception: return {}


def save_state(d):
    try:
        path = state_path()
        os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w') as f: json.dump(d, f)
    except Exception: pass


def harden_process():
    """Stop core dumps and same-user ptrace. Python still cannot wipe every copy of a password."""
    try:
        import ctypes
        import resource
        ctypes.CDLL(None).prctl(4, 0, 0, 0, 0)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    except Exception:
        pass


def table(cols, stretch=None):
    t = QTableWidget(0, len(cols)); t.setHorizontalHeaderLabels(cols); t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    t.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows); t.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
    t.verticalHeader().setVisible(False); t.horizontalHeader().setStretchLastSection(True); t.setAlternatingRowColors(True)
    return t


def fill(t, rows, resize=True):
    sel = t.currentRow(); t.setRowCount(len(rows))
    for r, row in enumerate(rows):
        for c, v in enumerate(row): t.setItem(r, c, QTableWidgetItem(str(v)))
    # Measuring every cell on a timer is most of the idle cost. Size once.
    if resize: t.resizeColumnsToContents()
    if 0 <= sel < len(rows): t.selectRow(sel)


def install_signal_wakeup(app):
    """Let Python notice SIGINT without a timer that wakes the GUI twice a second."""
    rsock, wsock = socket.socketpair()
    rsock.setblocking(False)
    wsock.setblocking(False)
    signal.set_wakeup_fd(wsock.fileno())
    from PyQt6.QtCore import QSocketNotifier
    notifier = QSocketNotifier(rsock.fileno(), QSocketNotifier.Type.Read, app)

    def drain(*_):
        try:
            while True:
                chunk = rsock.recv(4096)
                if not chunk:
                    break
        except (BlockingIOError, InterruptedError, OSError):
            pass

    notifier.activated.connect(drain)
    app._signal_wakeup = (rsock, wsock, notifier)
    return notifier


# ---------------------------------------------------------------- root approval
class RootDialog(QDialog):
    """The whole command is shown. Approve stays off until the end of it has been on screen."""
    def __init__(self, parent, req):
        super().__init__(parent); self.setWindowTitle('AIME - approve a root action?'); self.setMinimumWidth(560)
        from trustexe import command_size
        argv, why_not = root_check(req); self.argv = argv; self.seen_end = False
        purpose = purpose_for_request(req); self.purpose = purpose
        v = QVBoxLayout(self)
        v.addWidget(QLabel('<b>%s</b>' % purpose['feature']))
        v.addWidget(QLabel(purpose['why']))
        shown = argv or [str(req.get('tool') or ''), *map(str, req.get('argv') or [])]
        cmd = QPlainTextEdit(' '.join(shlex.quote(x) for x in shown)); cmd.setReadOnly(True); cmd.setMinimumHeight(80); self.cmd = cmd
        cmd.setFont(QFont('monospace')); v.addWidget(cmd, 1)
        self.size_note = QLabel(command_size(shown)); v.addWidget(self.size_note)
        if argv: v.addWidget(QLabel('If you approve, <b>only this exact command</b> runs once, and your system will ask for your <b>administrator password now</b>.<br>Nothing is remembered: the next request asks again. AIME itself never holds root.'))
        else:
            note = QLabel(why_not + ' It can only be denied. Run it yourself in a terminal if you really want it.'); note.setWordWrap(True); v.addWidget(note)
        bb = QDialogButtonBox(); self.ok = bb.addButton('Approve and enter password', QDialogButtonBox.ButtonRole.AcceptRole); self.no = bb.addButton('Deny', QDialogButtonBox.ButtonRole.RejectRole)
        self.ok.setEnabled(False); bb.accepted.connect(self.accept); bb.rejected.connect(self.reject); v.addWidget(bb)
        bar = cmd.verticalScrollBar(); bar.valueChanged.connect(self.check_end); bar.rangeChanged.connect(self.check_end)

    def showEvent(self, e):
        super().showEvent(e); QTimer.singleShot(150, self.mark_shown)

    def mark_shown(self):
        self.laid_out = True; self.check_end()

    def check_end(self, *_):
        """Approve turns on once the last line of the command has been scrolled into view."""
        if not getattr(self, 'laid_out', False): return
        bar = self.cmd.verticalScrollBar()
        if bar.value() >= bar.maximum(): self.seen_end = True
        if bar.maximum() > 0 and not self.seen_end: self.size_note.setText(self.size_note.text().split('  ')[0] + '  Scroll to the end of the command to approve it.')
        self.ok.setEnabled(bool(self.argv) and self.seen_end)

    def accept(self):
        if self.argv and self.seen_end: super().accept()


# ---------------------------------------------------------------- main window
class Main(QMainWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle('AIME'); self.resize(1100, 760)
        try:
            from local_ai.install import migrate_shadowed_host_config
            migrate_shadowed_host_config()
        except Exception:
            pass
        if in_flatpak() or os.environ.get('AIME_BUILD'):
            try:
                ensure_service()
            except Exception:
                pass
        self.turns = []; self.streams = []; self.projects = []; self.models = []; self.jobs = []; self.status = {}
        self._model_picked = False
        self._conversation = False
        self._work_active = False
        self._work_seen = False
        self.shown_root = set(); self.root_open = False; self.render_pending = False; self.busy_poll = False; self.root_waiting = {}; self.reattached = False
        self.state = load_state(); self.turns = [t for t in self.state.get('turns', []) if isinstance(t, dict) and 'text' in t][-60:]
        self.tabs = QTabWidget(); self.setCentralWidget(self.tabs)
        self.tray = None; self.jv = None
        self._pending_tabs = {}
        self.build_chat(); self.build_projects(); self.build_jobs(); self.build_peers(); self.build_bots(); self.build_hardware(); self.build_library(); self.build_tools(); self.build_settings(); self.build_about()
        self._order_tabs()
        import copyable; copyable.install(self)   # 2.8.0: copyable tables, lists and labels
        QTimer.singleShot(1500, self.first_run_paths)
        self._mem_offered = set()
        self.page_defs = [(k, self.tabs.tabText(i), self.tabs.widget(i)) for i, k in enumerate(PAGE_KEYS)]
        self.statusBar().showMessage('starting…')
        self.build_tray()
        self._show_port_warning()
        t0 = PAGE_KEYS.index('about')   # 2.0.3: AIME opens to About (donations) at every launch
        self.tabs.setCurrentIndex(min(t0, self.tabs.count() - 1)); self.tabs.currentChanged.connect(lambda i: self.save())
        try: jarvis_on = jarvis_default_on(read_cfg())
        except Exception: jarvis_on = True
        if jarvis_on: self.set_jarvis(True, persist=False, goto='about')
        self.render()
        self.timer = QTimer(self); self.timer.timeout.connect(self.poll); self.timer.start(2000); QTimer.singleShot(100, self.poll)
        QTimer.singleShot(600, self.maybe_offer_setup)  # status hint only; it does not open a dialog or a password prompt
        if os.environ.get('AIME_GUI_SCRIPT') and dev_tree(): QTimer.singleShot(2500, lambda: self.run_script(json.loads(os.environ['AIME_GUI_SCRIPT'])))   # test hook: drive the UI

    def ask_focus(self):
        '''2.8.4: Ask AIME launcher: bring the window up on Home with the cursor in the question box.'''
        try: self.user_show()
        except Exception: pass
        try: self.goto('chat')
        except Exception: pass
        self.inp.setFocus(); self.inp.selectAll()

    def run_script(self, steps):
        if not steps: return
        st, rest = steps[0], steps[1:]; delay = 300
        if isinstance(st, str): self.send(st)
        elif 'wait' in st: delay = int(st['wait'] * 1000)
        elif 'tab' in st: self.goto(PAGE_KEYS[st['tab']] if isinstance(st['tab'], int) else st['tab'])
        elif 'jarvis' in st: self.jv_toggle.setChecked(bool(st['jarvis']))
        elif 'mini' in st and self.jv: self.jv.show_mini() if st['mini'] else self.jv.mini and self.jv.mini.hide()
        elif 'state' in st and self.jv: self.jv.set_state(st['state'])
        elif 'caption' in st and self.jv: self.jv.captions.say(st['caption'], 60000)
        elif 'cfg' in st and self.jv: [self.jv_set(k, v) for k, v in st['cfg'].items()]
        elif 'say' in st: self.send(st['say'], from_input=False)
        elif 'look' in st and self.jv: self.jv.eyes_ctl().look(st['look'] or None, None, True, st['look'] or 'Look at my screen.')
        elif 'approval' in st and self.jv:
            from jarvis.eyes.ui import ApprovalDialog
            d = ApprovalDialog(self, st['approval'], 'xdotool', 'X11 and XWayland apps only'); d.setModal(False); d.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating); d.show(); QTimer.singleShot(500, lambda: (d.grab().save(st['grab_to']), d.close()))
        elif 'voice' in st and self.jv: self.jv.set_voice_feature(bool(st['voice']))
        elif 'talk' in st and self.jv: self.jv.talk_toggle()
        elif 'scroll' in st: b = self.settings_scroll.verticalScrollBar(); b.setValue(int(b.maximum() * float(st['scroll'])))
        elif 'consent' in st and self.jv:
            from jarvis.voice import deps as vdeps
            from jarvis.voice.ui import InstallDialog
            d = InstallDialog(self, vdeps.plan(stt=['tiny.en', 'base.en'], voice=None)); d.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating); d.show(); QTimer.singleShot(600, lambda: (d.grab().save(st['consent']), d.close()))
        elif 'grab_mini' in st and self.jv and self.jv.mini: self.jv.mini.grab().save(st['grab_mini'])
        elif 'grab_caps' in st and self.jv and self.jv.captions: self.jv.captions.grab().save(st['grab_caps'])
        elif 'grab' in st: self.grab().save(st['grab'])          # window screenshot without needing focus
        QTimer.singleShot(delay, lambda: self.run_script(rest))

    def goto(self, key):
        if self.jv and self.jv.shell: self.jv.shell.select(key)
        elif key in PAGE_KEYS: self.tabs.setCurrentIndex(PAGE_KEYS.index(key))

    def cur_page(self):
        return self.jv.shell.current() if self.jv and self.jv.shell else PAGE_KEYS[max(0, min(self.tabs.currentIndex(), len(PAGE_KEYS) - 1))]

    def jv_set(self, path, val):
        from jarvis import cfg
        cfg.set_path(self.jv.j, path, val); self.jv.apply_config(path)

    # ---- JARVIS Mode (optional; nothing is imported or running while it is off)
    def set_jarvis(self, on, persist=True, goto=None):
        if on and not self.jv:
            sys.path.insert(0, HERE)
            from jarvis import cfg
            from jarvis.runtime import Runtime
            from jarvis.settings_ui import JarvisSettings
            self.jv = Runtime(self)
            if persist: cfg.set_path(self.jv.j, 'enabled', True)
            here = self.cur_page(); self.jv.attach(); self.jv_detail = JarvisSettings(self.jv); self.jv_box.addWidget(self.jv_detail)
            self.jv.shell.select(goto if isinstance(goto, str) and goto in self.jv.shell.keys else here)
            self.jv_toggle.blockSignals(True); self.jv_toggle.setChecked(True); self.jv_toggle.blockSignals(False)
            self.jv_state.setText('On: HUD theme, orb, mini window (F6) and captions. Voice and vision follow in the next steps.')
        elif on and self.jv and isinstance(goto, str):
            self.jv.shell.select(goto)
        elif not on and self.jv:
            from jarvis import cfg
            here = self.cur_page(); jv = self.jv; self.jv = None
            cfg.set_path(jv.j, 'enabled', False)
            self.jv_box.removeWidget(self.jv_detail); self.jv_detail.deleteLater(); self.jv_detail = None
            jv.detach(); jv.deleteLater()
            self.goto(here if here in PAGE_KEYS else 'settings')
            self.jv_state.setText('Off: normal AIME window. No orb, voice or vision code is running.')
        self.save()

    # ---- chat
    def build_chat(self):
        w = QWidget(); v = QVBoxLayout(w); top = QHBoxLayout()
        top.addWidget(QLabel('Project')); self.c_proj = QComboBox(); self.c_proj.setMinimumWidth(160); top.addWidget(self.c_proj)
        top.addWidget(QLabel('Model')); self.c_model = QComboBox(); self.c_model.setMinimumWidth(280); top.addWidget(self.c_model)
        self.c_newproj = QPushButton('New project…'); top.addWidget(self.c_newproj); top.addStretch(1)
        self.c_clear = QPushButton('Clear'); top.addWidget(self.c_clear); v.addLayout(top)
        self.banner = QPushButton(); self.banner.setVisible(False); self.banner.setStyleSheet('QPushButton { background: #5a3b00; color: #ffd27a; padding: 6px; border: 1px solid #b07400; }'); self.banner.clicked.connect(self.review_root); v.addWidget(self.banner)
        self.talk_banner = QLabel('Press Esc to stop her talking'); self.talk_banner.setVisible(False)
        self.talk_banner.setStyleSheet('QLabel { background: #1a3a4a; color: #d6f3ff; padding: 6px; }'); v.addWidget(self.talk_banner)
        self.port_banner = QLabel(''); self.port_banner.setWordWrap(True); self.port_banner.setVisible(False)
        self.port_banner.setStyleSheet('QLabel { background: #4a1a1a; color: #ffd0d0; padding: 6px; }'); v.addWidget(self.port_banner)
        self.zram_bar = QFrame(); zb = QHBoxLayout(self.zram_bar); zb.setContentsMargins(8, 4, 8, 4)
        self.zram_label = QLabel('No zram or swap is on. A large model is more likely to be killed.'); self.zram_label.setWordWrap(True)
        self.zram_btn = QPushButton('Compressed memory'); self.zram_btn.clicked.connect(self.open_zram)
        zb.addWidget(self.zram_label, 1); zb.addWidget(self.zram_btn); self.zram_bar.setVisible(False); v.addWidget(self.zram_bar)
        self.view = QTextBrowser(); self.view.setOpenExternalLinks(True); v.addWidget(self.view, 1)
        self.planbar = QFrame(); self.planbar.setFrameShape(QFrame.Shape.StyledPanel); pb = QHBoxLayout(self.planbar); pb.setContentsMargins(8, 4, 8, 4)
        self.p_label = QLabel('No active job'); pb.addWidget(self.p_label, 1)
        self.b_go = QPushButton('▶ Go'); self.b_dl = QPushButton('⬇ Download'); self.p_which = QComboBox(); self.p_which.setAccessibleName('Suggested model')
        self.p_which.setPlaceholderText('Suggested model'); self.p_which.setToolTip('Suggested model to download'); self.p_which.setMinimumContentsLength(8); self.p_which.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon); self.p_which.setMinimumWidth(0); self.p_which.setVisible(False)
        self.p_excl = QLineEdit(); self.p_excl.setPlaceholderText('Exclude…'); self.p_excl.setToolTip('Model names to leave out of this job'); self.p_excl.setMinimumWidth(0)
        self.b_ex = QPushButton('Exclude'); self.b_ex.setToolTip('Leave this model out of the current job')
        self.b_stop = QPushButton('⏹ STOP'); self.b_status = QPushButton('Status'); self.b_mem = QPushButton('Free memory'); self.b_mem.setVisible(False)
        self.b_mem.clicked.connect(self.free_memory_clicked)
        for x in (self.b_go, self.b_dl, self.p_which, self.p_excl, self.b_ex, self.b_mem, self.b_status, self.b_stop): pb.addWidget(x)
        v.addWidget(self.planbar)
        row = QHBoxLayout(); self.inp = QPlainTextEdit(); self.inp.setMaximumHeight(84); self.inp.setPlaceholderText('Ask something or describe a coding task…  (Ctrl+Enter to send)')
        row.addWidget(self.inp, 1); self.b_send = QPushButton('Send'); self.b_send.setMinimumHeight(60); row.addWidget(self.b_send)
        self.b_rebuild = QPushButton('Rebuild from reference…'); self.b_rebuild.setMinimumHeight(60); self.b_rebuild.clicked.connect(self.rebuild_from_reference); row.addWidget(self.b_rebuild); v.addLayout(row)
        self.tabs.addTab(w, 'Chat')
        self.b_send.clicked.connect(lambda: self.send(self.inp.toPlainText().strip(), True))
        self.inp.installEventFilter(self)
        self.c_clear.clicked.connect(lambda: (self.turns.clear(), self.render()))
        self.b_go.clicked.connect(self.send_go)
        self.b_dl.clicked.connect(lambda: self.send(f'download {self.p_which.currentIndex() + 1}'))
        self.b_ex.clicked.connect(self.do_exclude)
        self.b_status.clicked.connect(lambda: self.send('status'))
        self.b_stop.clicked.connect(self.do_stop)
        self.c_newproj.clicked.connect(self.new_project)
        self.c_model.activated.connect(self.model_changed)

    def eventFilter(self, obj, ev):
        if obj is self.inp and ev.type() == QEvent.Type.KeyPress and ev.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and ev.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.send(self.inp.toPlainText().strip(), True); return True
        return super().eventFilter(obj, ev)

    def project(self): return self.c_proj.currentText() or 'scratch'

    def send(self, text, from_input=False, show_user=True, voice=False):
        if not text: return
        if from_input: self.inp.clear()
        if self.jv and self.jv.intercept(text, show_user): return     # JARVIS features that answer themselves (look at my screen, do: click ...)
        if show_user:
            self._conversation = True
            self.turns.append(self._turn('user', text))
        history = [{'role': t['role'], 'content': t['text']} for t in self.turns if t.get('text', '').strip() and t.get('role') in ('user', 'assistant')]
        turn = self._turn('assistant', ''); self.turns.append(turn)
        s = ChatStream(f'aime-agent/{self.project()}', text, voice, history); self.streams.append(s)
        if self.jv: self.jv.feed_user(text, voice) if show_user else self.jv.new_turn(voice)
        def on_delta(d):
            if d and '⏳ still working' in d:
                turn['text'] = apply_still_delta(turn['text'], d)
            else:
                turn['text'] = apply_chat_delta(turn['text'], d)
            self.render()
            if self.jv: self.jv.feed_ai(turn['text'])
        def on_thought(d):
            turn['text'] = apply_chat_delta(turn['text'], d, thinking=True); self.render()
        def on_done(err):
            if s.saw_content and err:
                turn['text'] += f'\n\n⚠️ connection problem: {err}'
            elif not s.saw_content:
                turn['text'] = finish_chat_text(turn['text'], s.shown_model, s.reason or err, s.saw_content, s.saw_thinking)
            if self.jv: self.jv._last_text = turn['text']; self.jv.end_turn()
            self.render(); self.save(); self.streams.remove(s) if s in self.streams else None
        s.delta.connect(on_delta); s.thought.connect(on_thought); s.finished_ok.connect(on_done); s.start(); self.render()

    def _turn(self, role, text):
        return {'role': role, 'text': text, 'at': time.time()}

    def rebuild_from_reference(self):
        from rebuild_ref import compose_reference, read_reference_file
        d = QDialog(self)
        d.setWindowTitle('Rebuild from a reference')
        d.setMinimumWidth(560)
        v = QVBoxLayout(d)
        note = QLabel('AIME rebuilds an app or a website in the current project from a spec, a file, or a screenshot. It writes files in that project. Nothing is downloaded, and this does not use root.')
        note.setWordWrap(True)
        v.addWidget(note)
        spec = QPlainTextEdit()
        spec.setPlaceholderText('Paste a spec, or leave this blank and pick a file or a screenshot.')
        spec.setMinimumHeight(120)
        v.addWidget(spec)
        chosen = {'name': '', 'text': '', 'shot': ''}
        label = QLabel('No file yet.')
        label.setWordWrap(True)
        v.addWidget(label)

        def pick():
            path, _filt = QFileDialog.getOpenFileName(d, 'Reference file')
            if not path:
                return
            info = read_reference_file(path)
            chosen['name'] = info['name']
            chosen['text'] = info['text']
            if info['kind'] == 'image':
                chosen['shot'] = 'The reference image is %s. Match its layout, wording, and sections.' % info['name']
            label.setText(info['name'])

        def shot():
            try:
                from jarvis import cfg as jcfg
                from jarvis.eyes import capture, vision
                from rebuild_ref import screenshot_reference
                chosen['name'], chosen['shot'] = screenshot_reference(self.jv.j if self.jv else jcfg.load(), capture.grab, vision, capture.wipe)
            except Exception as exc:
                QMessageBox.warning(d, 'AIME', str(exc)[:300])
                return
            label.setText(chosen['name'])

        buttons = QHBoxLayout()
        file_btn = QPushButton('Choose file…')
        file_btn.clicked.connect(pick)
        shot_btn = QPushButton('Screenshot')
        shot_btn.clicked.connect(shot)
        buttons.addWidget(file_btn)
        buttons.addWidget(shot_btn)
        buttons.addStretch(1)
        v.addLayout(buttons)
        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        box.accepted.connect(d.accept)
        box.rejected.connect(d.reject)
        v.addWidget(box)
        if not d.exec():
            return
        request = self.inp.toPlainText().strip()
        text = compose_reference(request, spec.toPlainText(), chosen['name'], chosen['text'], chosen['shot'])
        self.inp.clear()
        self.send(text, show_user=True)

    def local_turn(self, text, show_user=True):
        if show_user and text: self.turns.append(self._turn('user', text))
        turn = self._turn('assistant', ''); self.turns.append(turn)
        if self.jv: self.jv.feed_user(text) if (show_user and text) else self.jv.new_turn()
        return turn

    def local_update(self, turn, text, final=False):
        turn['text'] = text; self.render()
        if self.jv:
            self.jv.feed_ai(text)
            if final: self.jv._last_text = text; self.jv.end_turn()
        if final: self.save()

    def save(self):
        keep = [{'role': t['role'], 'text': t['text'][-20000:], **({'at': t['at']} if t.get('at') else {})} for t in self.turns[-60:]]
        save_state({'turns': keep, 'tab': self.cur_page(), 'project': self.project()})

    def closeEvent(self, ev):
        if self.jv: self.jv.stop_talking()                     # closing the window always silences AIME
        try:
            import privsession
            privsession.wipe()
        except Exception:
            pass
        self.save(); super().closeEvent(ev)

    # ---- tray + notifications (never raise or focus the window)
    def build_tray(self):
        self.tray = None
        if not QSystemTrayIcon.isSystemTrayAvailable(): return
        self.tray = QSystemTrayIcon(self.windowIcon(), self); m = QMenu(); a = QAction('Show AIME', self); a.triggered.connect(self.user_show); m.addAction(a)
        q = QAction('Quit', self); q.triggered.connect(QApplication.quit); m.addAction(q); self.tray.setContextMenu(m)
        self.tray.activated.connect(lambda r: self.user_show() if r == QSystemTrayIcon.ActivationReason.Trigger else None)
        self.tray.messageClicked.connect(self.user_show); self.tray.setToolTip('AIME'); self.tray.show()

    def user_show(self):                      # only ever called from an explicit user action (tray click, menu, launching the app again)
        self.showNormal(); self.raise_(); self.activateWindow()

    def notify(self, title, text):
        try:
            if self.tray and self.tray.supportsMessages(): self.tray.showMessage(title, text, QSystemTrayIcon.MessageIcon.Warning, 20000)
            else: subprocess.Popen(['notify-send', '-a', 'AIME', '-u', 'critical', title, text])
        except Exception:
            pass

    def render(self):
        if self.render_pending: return
        self.render_pending = True; QTimer.singleShot(120, self._render)

    def _render(self):
        self.render_pending = False; bar = self.view.verticalScrollBar(); at_end = bar.value() >= bar.maximum() - 20
        def head(turn):
            who = 'You' if turn['role'] == 'user' else 'AIME'
            if turn.get('at'):
                from localtime import format_local
                return '**%s**  %s' % (who, format_local(turn['at']))
            return '**%s**' % who
        md = '\n\n---\n\n'.join(head(t) + '\n\n' + t['text'] for t in self.turns) or '_Ask a question or describe a coding task. AIME shows its model plan first, then runs the job with live progress._'
        self.view.setMarkdown(md)
        if at_end: bar.setValue(bar.maximum())

    def do_exclude(self):
        t = self.p_excl.text().strip()
        if t: self.p_excl.clear(); self.send('exclude ' + t)

    def do_stop(self):
        if self.jv: self.jv.stop_talking()
        act = [j for j in self.jobs if j['status'] in ('running', 'pending')]
        for j in act: bg(lambda j=j: http('POST', f"/api/jobs/{j['id']}/stop", {}), lambda r, e: self.poll())

    def new_project(self):
        n, ok = QInputDialog.getText(self, 'New project', 'Project name (folder under ~/AIME-Projects):')
        if ok and n.strip(): bg(lambda: http('POST', '/api/projects', {'name': n.strip().replace('/', '-')}), lambda r, e: (self.poll(), self.c_proj.setCurrentText(n.strip())))

    def send_go(self):
        sug = self.p_which.currentText() if self.p_which.isVisible() else ''
        self.send(go_message(self.c_model.currentText(), sug, AUTO))

    def show_talk_hint(self, on):
        if hasattr(self, 'talk_banner'): self.talk_banner.setVisible(bool(on))

    def _show_port_warning(self):
        path = os.path.join(os.environ.get('XDG_STATE_HOME') or os.path.expanduser('~/.local/state'), 'aime-port-foreign.txt')
        try: text = open(path, encoding='utf-8').read().strip()
        except OSError: text = ''
        if text and hasattr(self, 'port_banner'):
            self.port_banner.setText(text)
            self.port_banner.setVisible(True)
            self.notify('AIME port in use', 'Another AIME is using port 8765. See the banner for the commands.')

    def _want_home_auto(self):
        return not self._model_picked

    def _apply_home_auto(self):
        if self.c_model.findText(AUTO) < 0:
            self.c_model.insertItem(0, AUTO)
        if self.c_model.currentText() != AUTO:
            self.c_model.blockSignals(True)
            self.c_model.setCurrentText(AUTO)
            self.c_model.blockSignals(False)
        if self._work_active:
            return
        project = next((p for p in self.projects if p.get('name') == self.project()), None)
        model = (project or {}).get('model') or {}
        if model.get('provider', 'auto') == 'auto' or getattr(self, '_auto_inflight', False):
            return
        self._auto_inflight = True
        name = self.project()
        def done(res, _err):
            self._auto_inflight = False
            if isinstance(res, dict) and ((res.get('model') or {}).get('provider') == 'auto'):
                for item in self.projects:
                    if item.get('name') == name:
                        item['model'] = {'provider': 'auto', 'model': 'auto'}
        bg(lambda: http('POST', '/api/projects', {'name': name, 'model': {'provider': 'auto', 'model': 'auto'}}), done)

    def note_work(self, active):
        active = bool(active)
        if self._work_seen and self._work_active and not active:
            self._model_picked = False
            self._conversation = False
            self._work_active = False
            self._work_seen = True
            self._apply_home_auto()
            return
        self._work_seen = True
        self._work_active = active

    def model_changed(self):
        self._model_picked = self.c_model.currentText() != AUTO
        if not self._model_picked:
            self._apply_home_auto()
            return
        name = self.project(); model = model_from_choice(self.c_model.currentText(), AUTO)
        bg(lambda: http('POST', '/api/projects', {'name': name, 'model': model}), lambda r, e: self.poll())

    # ---- projects
    def build_projects(self):
        w = QWidget(); h = QVBoxLayout(w); self.pl = QListWidget(); self.projects_section = VerticalSection('projects.list', self.pl, 420, label='Projects'); h.addWidget(self.projects_section)   # 2.0.3: full width, stacked
        right = QWidget(); f = QFormLayout(right); f.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.pj_name = QLabel('-', right); self.pj_model = QComboBox(right); self.pj_run = QComboBox(right); self.pj_excl = QLineEdit(right)
        self.pj_excl.setPlaceholderText('model names to never use in this project, comma separated')
        f.addRow('Project', self.pj_name); f.addRow('Model', self.pj_model); f.addRow('Run on', self.pj_run); f.addRow('Exclude', self.pj_excl)
        btn_host = QWidget(right); btns = QHBoxLayout(btn_host)
        self.pj_save = QPushButton('Save', btn_host); self.pj_use = QPushButton('Use in chat', btn_host); self.pj_open = QPushButton('Open folder', btn_host); self.pj_new = QPushButton('New project…', btn_host)
        for b in (self.pj_save, self.pj_use, self.pj_open, self.pj_new): btns.addWidget(b)
        f.addRow(btn_host); h.addWidget(right); self.tabs.addTab(scroll_vertical(w), 'Projects')
        self.pl.currentRowChanged.connect(self.pick_project); self.pj_new.clicked.connect(self.new_project)
        self.pj_use.clicked.connect(lambda: (self.c_proj.setCurrentText(self.pj_name.text()), self.goto('chat')))
        self.pj_open.clicked.connect(self.open_project_folder)
        self.pj_save.clicked.connect(self.save_project)

    def proj_dir(self, n):
        root = read_cfg().get('projectsRoot')
        return os.path.join(root or os.path.expanduser('~/AIME-Projects'), n)

    def open_project_folder(self):
        try: folder = self.proj_dir(self.pj_name.text())
        except Exception:
            self.statusBar().showMessage('Config file is unreadable. Not opening a project folder.'); return
        subprocess.Popen(['xdg-open', folder])

    def pick_project(self, i):
        if i < 0 or i >= len(self.projects): return
        p = self.projects[i]; self.pj_name.setText(p['name'])
        m = p.get('model') or {}; self.pj_model.setCurrentText(AUTO if m.get('provider') == 'auto' else f"{m.get('provider')}/{m.get('model')}"); self.pj_run.setCurrentText(p.get('runOn', 'auto'))
        try:
            with open(os.path.join(self.proj_dir(p['name']), '.aime', 'project.json')) as f: self.pj_excl.setText(', '.join(json.load(f).get('exclude', [])))
        except Exception: self.pj_excl.setText('')

    def save_project(self):
        n = self.pj_name.text(); t = self.pj_model.currentText()
        model = model_from_choice(t, AUTO)
        excl = [x.strip() for x in self.pj_excl.text().split(',') if x.strip()]
        def go():
            http('POST', '/api/projects', {'name': n, 'model': model, 'runOn': self.pj_run.currentText()})
            fp = os.path.join(self.proj_dir(n), '.aime', 'project.json')
            with open(fp) as f: j = json.load(f)
            j['exclude'] = excl
            with open(fp, 'w') as f: json.dump(j, f, indent=2)
        bg(go, lambda r, e: (QMessageBox.warning(self, 'AIME', str(e)) if e else self.statusBar().showMessage(f'saved project {n}', 4000), self.poll()))

    # ---- jobs
    def build_jobs(self):
        w = QWidget(); v = QVBoxLayout(w); self.jt = table(['ID', 'Project', 'Status', 'Started', 'Ended', 'Duration', 'Node', 'Model', 'Task'])
        self.jobs_section = VerticalSection('jobs.list', self.jt, 240, label='Jobs')
        self.jd = QPlainTextEdit(); self.jd.setReadOnly(True); self.jd.setFont(QFont('monospace', 9))
        self.detail_section = VerticalSection('jobs.detail', self.jd, 220, label='Job log')
        stack = QWidget(); stack_v = QVBoxLayout(stack); stack_v.setContentsMargins(0, 0, 0, 0)
        stack_v.addWidget(self.jobs_section); stack_v.addWidget(self.detail_section)
        v.addWidget(scroll_vertical(stack), 1)
        row = QHBoxLayout(); self.j_re = QPushButton('Reattach in chat'); self.j_cancel = QPushButton('Cancel job'); self.j_copy = QPushButton('Copy log'); self.j_save = QPushButton('Save log')
        row.addWidget(self.j_re); row.addWidget(self.j_cancel); row.addWidget(self.j_copy); row.addWidget(self.j_save); row.addStretch(1); v.addLayout(row)
        self.tabs.addTab(w, 'Jobs'); self.jt.itemSelectionChanged.connect(self.show_job); self.j_re.clicked.connect(self.reattach); self.j_cancel.clicked.connect(self.cancel_selected)
        self.j_copy.clicked.connect(self.copy_job_log); self.j_save.clicked.connect(self.save_job_log)

    def sel_job(self):
        r = self.jt.currentRow(); return self.jobs[r] if 0 <= r < len(self.jobs) else None

    def show_job(self):
        j = self.sel_job()
        if not j: return
        def done(res, err):
            if err or not res: return
            from localtime import format_duration, format_local
            lines = []
            if res.get('started'):
                lines.append('Started ' + format_local(res.get('started')))
            if res.get('ended'):
                lines.append('Ended ' + format_local(res.get('ended')))
            if res.get('started'):
                lines.append('Duration ' + (format_duration(res.get('started'), res.get('ended')) if res.get('ended') else format_duration(res.get('started'), now_ms=time.time() * 1000)))
            for event in res.get('events', []):
                if event.get('type') not in ('route', 'info', 'warn', 'error') or not event.get('text'):
                    continue
                stamp = format_local(event['at']) + ' ' if event.get('at') else ''
                lines.append(stamp + event.get('text', ''))
            body = '\n'.join(lines)
            if res.get('status') == 'error' and not res.get('result'):
                body += '\n\n=== ERROR ===\nThis job failed and did not record a result.'
            elif res.get('result'):
                body += '\n\n=== RESULT ===\n' + res['result']
            self.jd.setPlainText(body)
        bg(lambda: http('GET', f"/api/jobs/{j['id']}"), done)

    def reattach(self):
        j = self.sel_job()
        if j: self.goto('chat'); self.send(f"status {j['id'][:8]}")

    def copy_job_log(self):
        QApplication.clipboard().setText(self.jd.toPlainText())
        self.statusBar().showMessage('Job log copied', 3000)

    def save_job_log(self):
        j = self.sel_job()
        if not j: return
        folder = os.path.join(self.proj_dir(j.get('project') or 'scratch'), '.aime')
        os.makedirs(folder, exist_ok=True)
        dest = os.path.join(folder, 'job-%s.log' % str(j.get('id') or 'log'))
        try:
            with open(dest, 'w', encoding='utf-8') as f: f.write(self.jd.toPlainText())
        except OSError as e:
            QMessageBox.warning(self, 'AIME', str(e)[:300]); return
        self.statusBar().showMessage('Saved ' + dest, 5000)

    def cancel_selected(self):
        j = self.sel_job()
        if j: bg(lambda: http('POST', f"/api/jobs/{j['id']}/stop", {}), lambda r, e: self.poll())

    # ---- peers
    def build_peers(self):
        w = QWidget(); v = QVBoxLayout(w)
        note = QLabel('Peers are other AIME computers on this network. Nothing is trusted until you add it here and the other machine adds you back, with the same pairing code. The window stays on 127.0.0.1. LAN access is a separate switch, off until you turn it on. If the other machine cannot see this one, allow TCP 8766 and UDP 8767 from the local network in the firewall. Do not open them to the internet.')
        note.setWordWrap(True); v.addWidget(note)
        self.p_lan = QCheckBox('Let paired machines on this network connect (off by default)')
        self.p_lan.toggled.connect(self.lan_toggled); v.addWidget(self.p_lan)
        code_row = QHBoxLayout()
        self.p_code = QLabel('Pairing code: not set'); self.p_code.setWordWrap(True)
        self._pairing_code = ''
        self._pairing_shown = False
        self.b_show_code = QPushButton('Show')
        self.b_show_code.clicked.connect(self.toggle_pairing_code)
        self.p_warn = QLabel(''); self.p_warn.setWordWrap(True); self.p_warn.setVisible(False); v.addWidget(self.p_warn)
        code_row.addWidget(self.p_code, 1); code_row.addWidget(self.b_show_code)
        v.addLayout(code_row)
        row = QHBoxLayout()
        self.b_add_peer = QPushButton('Add peer…'); self.b_scan = QPushButton('Scan network'); self.b_code = QPushButton('Set pairing code…')
        self.b_add_peer.clicked.connect(lambda: self.peer_dialog()); self.b_scan.clicked.connect(self.scan_peers); self.b_code.clicked.connect(self.set_pairing_code)
        for b in (self.b_add_peer, self.b_scan, self.b_code): row.addWidget(b)
        row.addStretch(1); v.addLayout(row)
        self.p_lock = QLabel(''); self.p_lock.setWordWrap(True); self.p_lock.setVisible(False); v.addWidget(self.p_lock)
        self.p_same = QLabel(''); self.p_same.setWordWrap(True); self.p_same.setVisible(False); v.addWidget(self.p_same)
        self._moves_seen = set(); self._offering_move = False; self._peer_sig = None
        self.peer_rows = QVBoxLayout(); v.addLayout(self.peer_rows)
        v.addWidget(QLabel('Online now'))
        self.pt = table(['Machine', 'URL', 'Free RAM', 'Free VRAM', 'Models', 'Busy', 'Load', 'Last seen'])
        self.peers_section = VerticalSection('peers.online', self.pt, 280, label='Peers')
        v.addWidget(self.peers_section)
        foot = QLabel('A job can run on a paired machine. Its models appear as peer:<name>/…')
        foot.setWordWrap(True); v.addWidget(foot)
        self.tabs.addTab(scroll_vertical(w), 'Peers')
        QTimer.singleShot(0, self.refresh_peers)

    def _paint_pairing_code(self, fingerprint=None, has_key=None, warning=None):
        if fingerprint is not None: self._pairing_fp = fingerprint
        if has_key is not None: self._pairing_has_key = bool(has_key)
        if warning is not None: self._pairing_warning = warning
        secret = self._pairing_code if (self._pairing_shown and self._pairing_code) else ''
        self.p_code.setText(pairing_label(getattr(self, '_pairing_has_key', False), getattr(self, '_pairing_fp', ''), secret))
        self.b_show_code.setText('Hide' if secret else 'Show')
        self.b_show_code.setEnabled(bool(secret or getattr(self, '_pairing_has_key', False)))
        warn = getattr(self, '_pairing_warning', '') or ''
        if hasattr(self, 'p_warn'):
            self.p_warn.setText(warn)
            self.p_warn.setVisible(bool(warn))
        if hasattr(self, 'b_code'):
            self.b_code.setText('Generate new code' if warn else 'Set pairing code…')

    def toggle_pairing_code(self):
        if not self._pairing_code and getattr(self, '_pairing_has_key', False):
            path = os.path.join(os.environ.get('XDG_RUNTIME_DIR') or os.path.join('/tmp', 'aime-runtime-%s' % os.getuid()), 'aime', 'pairing-secret')
            try: self._pairing_code = open(path, encoding='utf-8').read().strip()
            except OSError: self._pairing_code = ''
        self._pairing_shown = not self._pairing_shown
        self._paint_pairing_code()

    def _paint_peer_rows(self, setup):
        if setup.get('enabled') is not None and hasattr(self, 'p_lan'):
            self.p_lan.blockSignals(True); self.p_lan.setChecked(bool(setup.get('enabled'))); self.p_lan.blockSignals(False)
            if hasattr(self, 's_lan'):
                self.s_lan.blockSignals(True); self.s_lan.setChecked(bool(setup.get('enabled'))); self.s_lan.blockSignals(False)
        if 'fingerprint' in setup or 'hasKey' in setup or 'warning' in setup:
            self._pairing_code = setup.get('code') or ''
            self._paint_pairing_code(setup.get('fingerprint') or '', bool(setup.get('hasKey') or setup.get('code')), setup.get('warning') or '')
        locks = []
        for row in setup.get('lockouts') or []:
            if isinstance(row, dict) and row.get('message'): locks.append(str(row.get('message')))
            elif isinstance(row, dict) and row.get('ip'): locks.append(lockout_message(row.get('ip'), row.get('minutes') or 1))
        if hasattr(self, 'p_lock'):
            self.p_lock.setText('\n'.join(locks)); self.p_lock.setVisible(bool(locks))
        same = setup.get('sameName') if isinstance(setup.get('sameName'), dict) else {}
        warning = same.get('warning') or (same_name_warning(same.get('name')) if same.get('name') else '')
        if hasattr(self, 'p_same'):
            self.p_same.setText(warning); self.p_same.setVisible(bool(warning))
        while self.peer_rows.count():
            item = self.peer_rows.takeAt(0)
            if item.widget(): item.widget().deleteLater()
        saved = setup.get('allow') if isinstance(setup.get('allow'), list) else setup.get('savedPeers') or []
        for peer in saved:
            if not isinstance(peer, dict): continue
            line = QWidget(); h = QHBoxLayout(line); h.setContentsMargins(0, 0, 0, 0)
            status = peer.get('status') or 'Not answering'
            lab = QLabel(f"{peer.get('name') or 'unnamed'}  {peer.get('url')}  {status}"); lab.setWordWrap(True); h.addWidget(lab, 1)
            for text, fn in (('Test', None), ('Edit', lambda p=peer: self.peer_dialog(p)), ('Remove', lambda p=peer: self.remove_peer(p))):
                b = QPushButton(text)
                if text == 'Test':
                    b.clicked.connect(lambda _=False, p=peer, btn=b: self.test_peer(p, btn))
                else:
                    b.clicked.connect(fn)
                h.addWidget(b)
            self.peer_rows.addWidget(line)
        self._peer_sig = (
            tuple((p.get('url'), p.get('name'), p.get('status')) for p in saved if isinstance(p, dict)),
            tuple(locks),
            warning,
        )

    def _apply_peer_book(self, st):
        if not hasattr(self, 'peer_rows') or getattr(self, '_offering_move', False): return
        saved = st.get('savedPeers')
        if not isinstance(saved, list): return
        lockouts = st.get('lockouts') or []
        same = st.get('sameName') if isinstance(st.get('sameName'), dict) else {}
        warning = same.get('warning') or ''
        sig = (
            tuple((p.get('url'), p.get('name'), p.get('status')) for p in saved if isinstance(p, dict)),
            tuple((row.get('message') or lockout_message(row.get('ip'), row.get('minutes') or 1)) for row in lockouts if isinstance(row, dict)),
            warning,
        )
        if sig != getattr(self, '_peer_sig', None):
            self._paint_peer_rows({'allow': saved, 'lockouts': lockouts, 'sameName': same})
        self._offer_moves(st.get('moves') or [])

    def _offer_moves(self, moves):
        if getattr(self, '_offering_move', False): return
        for mv in moves or []:
            if not isinstance(mv, dict): continue
            key = (mv.get('name') or '', mv.get('to') or '')
            if not key[0] or not key[1] or key in self._moves_seen: continue
            self._moves_seen.add(key)
            prompt = mv.get('prompt') or move_prompt(mv.get('name'), mv.get('ip') or '')
            self._offering_move = True
            try:
                yes = QMessageBox.question(self, 'AIME', prompt) == QMessageBox.StandardButton.Yes
            finally:
                self._offering_move = False
            if not yes: continue
            self.apply_peer_setup({'remove': mv.get('from'), 'add': {'url': mv.get('to'), 'name': mv.get('name') or ''}})
            return

    def refresh_peers(self):
        try:
            setup = http('GET', '/api/peers/setup')
        except Exception:
            c = {}
            try: c = read_cfg()
            except Exception: c = {}
            allow = (c.get('peers') or {}).get('allow') or []
            names = (c.get('peers') or {}).get('names') or {}
            key = c.get('apiKey') or ''
            short = bool(key) and len(str(key)) < 64
            setup = {'enabled': bool((c.get('peer') or {}).get('enabled')), 'hasKey': bool(key), 'code': '', 'fingerprint': '', 'warning': 'This pairing code is the old short kind. Generate a new code. Port 8766 stays closed until you do.' if short else '', 'allow': [{'url': u, 'name': names.get(u, ''), 'status': 'Not answering'} for u in allow]}
        self._paint_peer_rows(setup)
        self._offer_moves(setup.get('moves') or [])

    def lan_toggled(self, on):
        if not on:
            self.apply_peer_setup({'enabled': False})
            return
        if not getattr(self, '_pairing_has_key', False):
            self.apply_peer_setup({'generate': True, 'enabled': True})
            path = os.path.join(os.environ.get('XDG_RUNTIME_DIR') or os.path.join('/tmp', 'aime-runtime-%s' % os.getuid()), 'aime', 'pairing-secret')
            try:
                secret = open(path, encoding='utf-8').read().strip()
            except OSError:
                secret = ''
            if secret:
                QMessageBox.information(self, 'AIME', 'AIME generated this pairing code. Type the same code on the other machine. It is not sent over the network.\n\n' + secret)
            else:
                QMessageBox.warning(self, 'AIME', 'Set pairing code first.')
            return
        self.apply_peer_setup({'enabled': True})

    def set_pairing_code(self):
        self.apply_peer_setup({'generate': True})
        path = os.path.join(os.environ.get('XDG_RUNTIME_DIR') or os.path.join('/tmp', 'aime-runtime-%s' % os.getuid()), 'aime', 'pairing-secret')
        try:
            secret = open(path, encoding='utf-8').read().strip()
        except OSError:
            secret = ''
        if secret:
            QMessageBox.information(self, 'Pairing secret', 'AIME generated this secret. Type it on the other machine. It is not sent over the network.\n\n' + secret)

    def apply_peer_setup(self, body):
        try:
            http('POST', '/api/peers/setup', body, timeout=8)
        except Exception as e:
            self.statusBar().showMessage('Could not update peers: ' + str(e)[:160], 6000)
        self.refresh_peers()

    def peer_dialog(self, existing=None):
        d = QDialog(self); d.setWindowTitle('Edit peer' if existing else 'Add peer'); d.setMinimumWidth(420)
        f = QFormLayout(d)
        name = QLineEdit(existing.get('name') if existing else ''); addr = QLineEdit(existing.get('url') if existing else '')
        addr.setPlaceholderText('LAN IP, or LAN IP and port')
        code = QLineEdit(); code.setEchoMode(QLineEdit.EchoMode.Password); code.setPlaceholderText('same code as the other machine')
        f.addRow('Name', name); f.addRow('LAN address', addr); f.addRow('Pairing code', code)
        hint = QLabel('AIME checks the address is on a local network, then tries the link. The other machine must add this one too. Scan results are not saved until you add them here.')
        hint.setWordWrap(True); f.addRow(hint)
        buttons = QHBoxLayout(); test = QPushButton('Test'); save = QPushButton('Save'); cancel = QPushButton('Cancel')
        for b in (test, save, cancel): buttons.addWidget(b)
        f.addRow(buttons)
        out = {'ok': False}
        def commit():
            body = {'add': {'url': addr.text().strip(), 'name': name.text().strip()}}
            if code.text().strip(): body['apiKey'] = code.text().strip()
            if existing and existing.get('url') and existing['url'] != addr.text().strip():
                body['remove'] = existing['url']
            try: http('POST', '/api/peers/setup', body, timeout=8)
            except Exception as e:
                QMessageBox.warning(d, 'AIME', str(e)[:300]); return False
            out['ok'] = True; d.accept(); return True
        def do_test():
            def show(res):
                if res.get('ok') and res.get('name') and not name.text().strip(): name.setText(res['name'])
                box = QMessageBox.information if res.get('ok') else QMessageBox.warning
                box(d, 'AIME', probe_message(res))
            self._probe_later(addr.text().strip(), code.text().strip(), show, (test, save), hint)
        def do_save():
            def finish(res):
                text = probe_message(res)
                if res.get('reason') == 'mismatch':
                    QMessageBox.warning(d, 'AIME', text); return
                if not res.get('ok') and (res.get('reason') == 'rejected' or address_rejected(text)):
                    QMessageBox.warning(d, 'AIME', text); return
                if res.get('ok'):
                    if res.get('name') and not name.text().strip(): name.setText(res['name'])
                    QMessageBox.information(d, 'AIME', probe_message(res))
                    commit(); return
                if QMessageBox.question(d, 'AIME', save_anyway_prompt(text)) != QMessageBox.StandardButton.Yes: return
                commit()
            self._probe_later(addr.text().strip(), code.text().strip(), finish, (test, save), hint)
        test.clicked.connect(do_test); save.clicked.connect(do_save); cancel.clicked.connect(d.reject)
        if d.exec() and out['ok']: self.refresh_peers()

    def _probe_address(self, url, code=''):
        problem = peer_target_error(url)
        if problem:
            return {'ok': False, 'reason': 'rejected', 'message': problem, 'error': problem}
        body = {'url': url}
        if code: body['apiKey'] = code
        try:
            res = http('POST', '/api/peers/test', body, timeout=8)
        except Exception as e:
            text = str(e)[:300]
            reason = 'rejected' if address_rejected(text) else 'unreachable'
            return {'ok': False, 'reason': reason, 'message': text, 'error': text}
        return res if isinstance(res, dict) else {'ok': False, 'reason': 'unreachable', 'message': ''}

    def _probe_later(self, url, code, on_result, buttons=(), hint=None):
        """POST /api/peers/test off the window thread. Buttons stay off until it returns."""
        for b in buttons:
            b.setEnabled(False)
        previous = hint.text() if hint is not None else ''
        if hint is not None:
            hint.setText('Testing...')
        self.statusBar().showMessage('Testing...')
        def done(res, err):
            self.statusBar().clearMessage()
            for b in buttons:
                try: b.setEnabled(True)
                except RuntimeError: pass
            if hint is not None:
                try: hint.setText(previous)
                except RuntimeError: pass
            if err or not isinstance(res, dict):
                text = str(err)[:300] if err else 'Nothing answered at that address (is AIME open there, and is port 8766 allowed?)'
                res = {'ok': False, 'reason': 'unreachable', 'message': text, 'error': text}
            on_result(res)
        bg(lambda: self._probe_address(url, code), done)

    def test_peer(self, peer, button=None):
        buttons = (button,) if button is not None else ()
        if button is not None:
            button.setText('Testing...')
        def show(res):
            if button is not None:
                try: button.setText('Test')
                except RuntimeError: pass
            box = QMessageBox.information if res.get('ok') else QMessageBox.warning
            box(self, 'AIME', probe_message(res))
            self.refresh_peers()
        self._probe_later(peer.get('url') or '', '', show, buttons)

    def remove_peer(self, peer):
        if QMessageBox.question(self, 'AIME', f"Remove {peer.get('name') or peer.get('url')}?") != QMessageBox.StandardButton.Yes: return
        self.apply_peer_setup({'remove': peer.get('url')})

    def scan_peers(self):
        def done(res, err):
            if err or not isinstance(res, dict):
                QMessageBox.warning(self, 'AIME', str(err)[:300] if err else 'Scan failed.'); return
            self._offer_moves(res.get('moves') or [])
            found = res.get('found') or []
            same = res.get('sameName') if isinstance(res.get('sameName'), dict) else {}
            if same.get('name') and any((item.get('name') or '') == same.get('name') for item in found):
                QMessageBox.warning(self, 'AIME', same.get('warning') or same_name_warning(same.get('name')))
            if not found:
                QMessageBox.information(self, 'AIME', 'No other AIME computer answered. On the other machine, open Peers and click Scan as well, with LAN access on. AIME only answers a scan while that window is open. Nothing was added.'); return
            d = QDialog(self); d.setWindowTitle('Machines on this network'); v = QVBoxLayout(d)
            note = QLabel('These machines announced themselves. Nothing is added until you click Add and enter the pairing code.'); note.setWordWrap(True); v.addWidget(note)
            for item in found:
                line = QHBoxLayout(); lab = QLabel(f"{item.get('name') or 'AIME'}  {item.get('url')}  {item.get('fingerprint') or ''}"); lab.setWordWrap(True); line.addWidget(lab, 1)
                b = QPushButton('Add'); b.clicked.connect(lambda _=False, it=item: (d.accept(), self.peer_dialog({'name': it.get('name') or '', 'url': it.get('url') or ''}))); line.addWidget(b); v.addLayout(line)
            close = QPushButton('Close'); close.clicked.connect(d.reject); v.addWidget(close); d.exec()
        bg(lambda: http('POST', '/api/peers/scan', {}, timeout=8), done)

    def run_bg_http(self, method, path, body, timeout, cb):
        bg(lambda: http(method, path, body, timeout=timeout), cb)

    def build_hardware(self):
        from hardwarepage import HardwarePage   # 2.8.0
        self.hardware_page = HardwarePage(self, http, bg)
        self.tabs.addTab(self.hardware_page, 'Hardware')

    def first_run_paths(self):
        """2.8.0: ask once where AIME saves projects, library downloads and models, then use it everywhere."""
        try: st = http('GET', '/api/paths', timeout=5)
        except Exception: return
        if not isinstance(st, dict) or 'chosen' not in st or st.get('chosen') or st.get('pending'): return
        from firstpaths import PathsDialog
        PathsDialog(self, http, st).exec()

    def build_bots(self):
        from botspage import BotsPage
        self.bots_page = BotsPage(self, open_external)
        self.tabs.addTab(self.bots_page, 'Bots')

    def _order_tabs(self):
        # 2.0: Home (Chat) first, then every other tab A-Z. Hidden tabs leave no gap because the tab bar only lists real tabs.
        label_key = {'Chat': 'chat', 'About': 'about', 'Bots': 'bots', 'Hardware': 'hardware', 'Jobs': 'jobs', 'Library': 'library', 'Local AI': 'tools', 'Peers': 'peers', 'Projects': 'projects', 'Settings': 'settings'}
        pages = [(self.tabs.tabText(i), self.tabs.widget(i)) for i in range(self.tabs.count())]
        self.tabs.clear()
        for key in PAGE_KEYS:
            for text, w in pages:
                if label_key.get(text) == key: self.tabs.addTab(w, 'Home' if key == 'chat' else text)

    def build_library(self):
        from librarypage import LibraryPage   # 2.5.0: Offline Library (Project Nomad inside AIME)
        self.library_page = LibraryPage(self, http, bg, open_external)
        self.tabs.addTab(self.library_page, 'Library')

    def build_tools(self):
        from local_ai.page import LocalAiPage
        self.tools_page = LocalAiPage(self)
        self.tabs.addTab(self.tools_page, 'Local AI')

    def build_about(self):
        from service_build import local_build
        w = QWidget(); v = QVBoxLayout(w)
        icon = os.path.join(HERE, '..', 'assets', 'icons', 'hicolor', '128x128', 'apps', APP_ID + '.png')
        if os.path.isfile(icon):
            logo = QLabel(); logo.setPixmap(QPixmap(icon)); logo.setAlignment(Qt.AlignmentFlag.AlignCenter); v.addWidget(logo)
        title = QLabel('AIME'); title.setAlignment(Qt.AlignmentFlag.AlignCenter); v.addWidget(title)
        build = local_build()
        ver = QLabel('Version 3.0.0' + (f'  ({build})' if build else ''))
        ver.setAlignment(Qt.AlignmentFlag.AlignCenter); ver.setWordWrap(True); v.addWidget(ver)
        # 2.0.3: Donations, near the top and hard to miss. 2.5.0: bigger, and it flashes at launch.
        don = QLabel('<div style="font-size:18pt"><b>❤ Keep AIME free: please donate ❤</b></div>'
                     '<p>AIME is free and open source, built by one disabled Navy veteran with no company behind it. '
                     'Every model test, bug fix and new feature costs real money in AI tools and test hardware. '
                     'If AIME saves you time or money, please chip in. Even $3 keeps the next version coming.</p>')
        don.setWordWrap(True); don.setTextFormat(Qt.TextFormat.RichText); don.setAlignment(Qt.AlignmentFlag.AlignCenter)
        don.setStyleSheet('QLabel { border: 3px solid #ffb000; border-radius: 10px; padding: 12px; }')
        v.addWidget(don)
        give = QPushButton('❤  Donate on GitHub Sponsors')
        give.setMinimumHeight(48); give.setStyleSheet('QPushButton { font-size: 14pt; font-weight: bold; background: #ffb000; color: #111; border-radius: 8px; padding: 8px; }')
        give.clicked.connect(lambda _=False: open_external('https://github.com/sponsors/venuspcs'))
        v.addWidget(give)
        # 2.5.0: the donation box flashes for the first 20 seconds of every launch (on purpose), and a Donate
        # button stays in the status bar on every tab.
        self._don_flash = 0
        def flash():
            self._don_flash += 1
            col = '#ff3b3b' if self._don_flash % 2 else '#ffb000'
            don.setStyleSheet('QLabel { border: 4px solid %s; border-radius: 10px; padding: 12px; }' % col)
            if self._don_flash >= 28: self._don_timer.stop(); don.setStyleSheet('QLabel { border: 4px solid #ffb000; border-radius: 10px; padding: 12px; }')
        self._don_timer = QTimer(w); self._don_timer.timeout.connect(flash); self._don_timer.start(700)
        sb = QPushButton('❤ Donate'); sb.setStyleSheet('QPushButton { font-weight: bold; background: #ffb000; color: #111; border-radius: 6px; padding: 2px 10px; }')
        sb.clicked.connect(lambda _=False: self.goto('about')); self.statusBar().addPermanentWidget(sb)
        lic = QLabel('License: GPL-3.0-or-later'); lic.setAlignment(Qt.AlignmentFlag.AlignCenter); v.addWidget(lic)
        def button(text, url):
            b = QPushButton(text); b.clicked.connect(lambda _=False, u=url: open_external(u)); v.addWidget(b)
        button('Source code', 'https://github.com/venuspcs/cyberdeck-os')
        button('Report a bug', 'https://github.com/venuspcs/cyberdeck-os/issues/new?template=aime_bug.yml')
        self.about_hw = QLabel('Hardware profile loads when the service is up.')
        self.about_hw.setWordWrap(True)
        v.addWidget(self.about_hw)
        from update_ui import UpdatePanel
        self.update_panel = UpdatePanel('3.0.0', w)
        v.addWidget(self.update_panel)
        v.addStretch(1)
        self.tabs.addTab(w, 'About')

    # ---- settings
    def build_settings(self):

        w = QWidget(); v = QVBoxLayout(w); f = QFormLayout()
        self.s_name = QLineEdit(); self.s_name.setPlaceholderText("this computer's hostname")
        self.s_delay = QSpinBox(); self.s_delay.setRange(0, 120); self.s_delay.setSuffix(' s'); self.s_ask = QCheckBox('Wait for my reply when a better model is available to download')
        self.s_cat = QCheckBox('Check the Ollama library for newer/better models (when online)'); self.s_max = QSpinBox(); self.s_max.setRange(0, 400); self.s_max.setSpecialValueText('no limit'); self.s_max.setSuffix(' B params')
        self.s_margin = QDoubleSpinBox(); self.s_margin.setRange(0, 16); self.s_margin.setSuffix(' GB'); self.s_excl = QLineEdit(); self.s_win = QSpinBox(); self.s_win.setRange(30, 3600); self.s_win.setSuffix(' s')
        f.addRow('Name of this machine', self.s_name)
        f.addRow('Pause before a job starts', self.s_delay); f.addRow('', self.s_ask); f.addRow('', self.s_cat); f.addRow('Largest model on this machine', self.s_max)
        f.addRow('Keep free RAM', self.s_margin); f.addRow('Never use models (comma separated)', self.s_excl); f.addRow('Chat stream window', self.s_win); v.addLayout(f)
        lan = QGroupBox('LAN peers')
        lv = QVBoxLayout(lan)
        self.s_lan = QCheckBox('Let paired machines on this network connect (off by default)')
        self.s_lan.toggled.connect(self.lan_toggled)
        hint = QLabel('Off until you turn it on. The window and the API stay on 127.0.0.1. The peer port is TCP 8766, and discovery is UDP 8767, local network only. If the other machine cannot see this one, allow those in the firewall. Do not open them to the internet. Both machines must enter the same pairing code and add each other.')
        hint.setWordWrap(True); lv.addWidget(self.s_lan); lv.addWidget(hint); v.addWidget(wrap_box(lan))
        row = QHBoxLayout()
        for text, fn in (('Save && restart service', self.save_settings), ('Start service', lambda: self.svc('start')), ('Restart service', lambda: self.svc('restart')), ('View log', self.show_log), ('Check dependencies', self.check_deps)):
            b = QPushButton(text.replace('&&', '&')); b.clicked.connect(fn); row.addWidget(b)
        row.addStretch(1); v.addLayout(row)
        mem = QGroupBox('Free up memory for big models')
        mv = QVBoxLayout(mem)
        self.s_mem = QCheckBox('Before a model that will not fit, offer to close my largest apps (off by default)')
        self.s_mem_mode = QComboBox(); self.s_mem_mode.addItem('Ask first', 'ask'); self.s_mem_mode.addItem('Automatic', 'auto')
        note = QLabel('AIME unloads its other models first. It then asks those apps to quit (it never force-kills them, never touches another user, and never uses sudo). If that is still not enough, the model is not loaded.')
        note.setWordWrap(True); mv.addWidget(self.s_mem); mv.addWidget(self.s_mem_mode); mv.addWidget(note); v.addWidget(wrap_box(mem))
        bal = QGroupBox('Multi-machine load balancing')
        bv = QVBoxLayout(bal)
        self.s_balance = QCheckBox('Split a job across paired machines when two or more are paired')
        self.s_balance.setChecked(True)
        bnote = QLabel('Heavy steps go to the machine with the most free VRAM and the highest score. Summaries, tests, lint, and small models go to a less powerful machine. A CPU-only machine with no swap stays at one 4B-class model. Turn this off to keep every step on this computer.')
        bnote.setWordWrap(True); bv.addWidget(self.s_balance); bv.addWidget(bnote); v.addWidget(wrap_box(bal))
        hw = QGroupBox('Hardware')
        hv = QVBoxLayout(hw)
        self.hw_text = QLabel('The service reads the CPU, RAM, swap, and GPU on startup. No password is used.')
        self.hw_text.setWordWrap(True)
        self.hw_btn = QPushButton('Hardware check')
        self.hw_btn.setToolTip('Opt-in. Steps through CPU, a checked RAM sample, then the smallest installed model at larger contexts. It stops if a sensor gets too hot.')
        self.hw_btn.clicked.connect(self.start_hardware_check)
        hv.addWidget(self.hw_text); hv.addWidget(self.hw_btn); v.addWidget(wrap_box(hw))
        self.s_info = QPlainTextEdit(); self.s_info.setReadOnly(True)
        self.log_section = VerticalSection('settings.log', self.s_info, 180, label='Service log')
        v.addWidget(self.log_section)
        rp = QGroupBox('Remember administrator password (optional, off by default)')
        rpv = QVBoxLayout(rp)
        warn = QLabel('While this is on, a password you enter for AIME install, update, or repair is kept in this app\'s memory only, for a limited time. Anything that compromised AIME could use it to run those same allowlisted install/update/repair steps as root. It is never written to AIME\'s config, never logged, and never sent over the network. The coding agent and chat cannot use it. The password is forgotten when the timer ends, when a job finishes (if you chose that), when you press Forget, when you turn this off, and when AIME exits, crashes, or the machine reboots.')
        warn.setWordWrap(True)
        rpv.addWidget(warn)
        if not helper_present():
            missing = QLabel('The install helper is not on this computer yet, so a remembered password cannot be used. Set up this computer copies it into place and asks for your password. Until it is there, install and update still ask for your password each time they need it.')
            missing.setWordWrap(True)
            rpv.addWidget(missing)
        self.s_remember = QCheckBox('Remember my password for install, update, and repair only')
        self.s_remember.setChecked(False)
        rpv.addWidget(self.s_remember)
        self.s_remember_for = QComboBox()
        self.s_remember_for.addItem('1 minute', '1m')
        self.s_remember_for.addItem('5 minutes', '5m')
        self.s_remember_for.addItem('15 minutes', '15m')
        self.s_remember_for.addItem('When the job is finished', 'job')
        rpv.addWidget(self.s_remember_for)
        self.s_remember_left = QLabel('No password is stored.')
        rpv.addWidget(self.s_remember_left)
        forget_row = QHBoxLayout()
        self.s_forget = QPushButton('Forget password')
        self.s_forget.clicked.connect(self.forget_password)
        forget_row.addWidget(self.s_forget)
        forget_row.addStretch(1)
        rpv.addLayout(forget_row)
        self.s_remember.toggled.connect(self.remember_toggled)
        v.addWidget(wrap_box(rp))
        self.remember_timer = QTimer(self)
        self.remember_timer.timeout.connect(self.refresh_remember_label)
        self.s_setup = QPushButton('Set up this computer')
        self.s_setup.clicked.connect(self.offer_setup)
        v.addWidget(self.s_setup)
        sec = QLabel('<b>Security:</b> AIME and its agents run as your user and never have root. If an agent needs root it can only <i>ask</i>; you see the exact command here and approve it with your password, each time. A remembered password is never used for those agent requests.')
        sec.setWordWrap(True)
        sec.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
        v.addWidget(sec)
        g = QGroupBox('JARVIS Mode (optional)'); gv = QVBoxLayout(g)
        self.jv_toggle = QCheckBox('Enable JARVIS Mode')
        try: self.jv_toggle.setChecked(jarvis_default_on(read_cfg()))
        except Exception: self.jv_toggle.setChecked(True)
        gv.addWidget(self.jv_toggle)
        self.jv_state = QLabel('Off: normal AIME window. No orb, voice or vision code is running.'); gv.addWidget(self.jv_state)
        self.jv_box = QVBoxLayout(); gv.addLayout(self.jv_box); self.jv_toggle.toggled.connect(self.set_jarvis); v.insertWidget(0, wrap_box(g))
        sc = self.settings_scroll = QScrollArea(); sc.setWidgetResizable(True); sc.setFrameShape(QFrame.Shape.NoFrame); sc.setWidget(w)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        w.setMinimumWidth(0)
        self.tabs.addTab(sc, 'Settings'); self.load_settings()

    def load_settings(self):
        try: c = read_cfg()
        except Exception:
            self.statusBar().showMessage('Config file is unreadable. Settings were not loaded.'); c = {}
        r = c.get('router', {}); self.s_name.setText(str(c.get('nodeName') or '')); self.s_delay.setValue(c.get('plan', {}).get('delaySec', 10)); self.s_ask.setChecked(c.get('plan', {}).get('askOnSuggestions', True))
        self.s_cat.setChecked(c.get('catalog', {}).get('enabled', True)); self.s_max.setValue(int(r.get('maxParamsB') or 0)); self.s_margin.setValue(r.get('marginGB', 3))
        ex = r.get('exclude') or []
        if isinstance(ex, str): ex = [x.strip() for x in ex.split(',') if x.strip()]
        self.s_excl.setText(', '.join(ex)); w = c.get('streamWindowSec'); self.s_win.setValue(900 if not w or w == 270 else w)   # 2.0.3: 15-minute default
        mf = c.get('memoryFree') or {}
        if hasattr(self, 's_balance'):
            self.s_balance.setChecked((c.get('balance') or {}).get('enabled', True))
        if hasattr(self, 's_mem'):
            self.s_mem.setChecked(bool(mf.get('enabled')))
            ix = self.s_mem_mode.findData(mf.get('mode') or 'ask')
            self.s_mem_mode.setCurrentIndex(ix if ix >= 0 else 0)
        priv = c.get('privileges') or {}
        self.s_remember.blockSignals(True)
        self.s_remember.setChecked(bool(priv.get('rememberPassword')))
        self.s_remember.blockSignals(False)
        mode = priv.get('rememberFor') or '15m'
        idx = self.s_remember_for.findData(mode)
        self.s_remember_for.setCurrentIndex(idx if idx >= 0 else 2)
        self.refresh_remember_label()

    def save_settings(self):
        try: c = read_cfg()
        except Exception:
            self.statusBar().showMessage('Settings were not saved: the config file is unreadable.'); return
        c['nodeName'] = self.s_name.text().strip()
        c.setdefault('plan', {}).update({'delaySec': self.s_delay.value(), 'askOnSuggestions': self.s_ask.isChecked()}); c.setdefault('catalog', {})['enabled'] = self.s_cat.isChecked()
        r = c.setdefault('router', {}); r['maxParamsB'] = self.s_max.value() or None; r['marginGB'] = self.s_margin.value(); r['exclude'] = [x.strip() for x in self.s_excl.text().split(',') if x.strip()]
        c['streamWindowSec'] = self.s_win.value()
        c['memoryFree'] = {'enabled': bool(self.s_mem.isChecked()), 'mode': self.s_mem_mode.currentData() or 'ask'}
        c['balance'] = {'enabled': bool(self.s_balance.isChecked())}
        priv = c.setdefault('privileges', {})
        priv['rememberPassword'] = bool(self.s_remember.isChecked())
        priv['rememberFor'] = self.s_remember_for.currentData() or '15m'
        # Never write a password or leftover secret key here.
        for k in list(priv):
            if k.lower() in ('password', 'secret', 'sudo-password', 'admin-password', 'remembered-password'):
                del priv[k]
        write_cfg(c); self.svc('restart')

    def remember_toggled(self, on):
        if not on:
            self.forget_password()
            return
        ok = QMessageBox.warning(
            self, 'AIME',
            'While this is on, a password you enter for install, update, or repair is kept in memory for a limited time. '
            'Anything that compromised AIME could use it to run those allowlisted steps as root.\n\n'
            'The coding agent and chat will still ask every time. Turn this off, press Forget, wait for the timer, or close AIME to wipe it.',
            QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if ok != QMessageBox.StandardButton.Ok:
            self.s_remember.blockSignals(True)
            self.s_remember.setChecked(False)
            self.s_remember.blockSignals(False)

    def forget_password(self):
        import privsession
        privsession.wipe()
        self.refresh_remember_label()

    def refresh_remember_label(self):
        import privsession
        if not self.s_remember.isChecked() and privsession.held():
            privsession.wipe()
        self.s_remember_left.setText(privsession.remaining_label())
        if privsession.held():
            if not self.remember_timer.isActive(): self.remember_timer.start(1000)
        else:
            self.remember_timer.stop()

    def remember_mode(self):
        return self.s_remember_for.currentData() or '15m'

    def offer_remembered_password(self):
        """Prompt once, store in RAM with the chosen timer. Used only by Local AI install/update/repair."""
        import privsession
        if not self.s_remember.isChecked():
            return False
        if privsession.held():
            return True
        pw, ok = QInputDialog.getText(self, 'AIME', 'Administrator password for this install, update, or repair (kept in memory only, forgotten on the timer you chose):', QLineEdit.EchoMode.Password)
        if not ok or not pw:
            return False
        privsession.hold(pw, self.remember_mode())
        pw = ''
        self.refresh_remember_label()
        return privsession.held()

    def svc(self, what):
        if in_flatpak():
            # The Flatpak window starts its own server. These buttons do not call systemctl.
            if what in ('restart', 'start'):
                active = [j for j in getattr(self, 'jobs', []) if j.get('status') in ('running', 'pending')]
                if active:
                    QMessageBox.warning(self, 'AIME', 'A job is still running. Restart after it finishes so it is not stopped.')
                    return
                import service_build
                note = service_build.host_port_conflict(int(os.environ.get('AIME_PORT', '8765')))
                if note:
                    service_build.write_port_warning(note)
                    QMessageBox.warning(self, 'AIME', note)
                    return
                service_build.stop_listeners(int(os.environ.get('AIME_PORT', '8765')), skip_host=True)
                _start_backend()
                self.statusBar().showMessage('Restarted the AIME service from this install.', 5000)
                QTimer.singleShot(800, self.poll)
                return
            self.statusBar().showMessage('The Flatpak starts AIME itself. Stop is not used here.'); return
        def go(): subprocess.run(['systemctl', '--user', what, 'aime'], capture_output=True, timeout=20); time.sleep(1.5)
        bg(go, lambda r, e: (self.statusBar().showMessage(f'service {what} done', 4000), self.poll()))

    def show_log(self):
        def flatpak_log():
            home = os.path.expanduser('~')
            cands = []
            if os.environ.get('XDG_STATE_HOME'):
                cands.append(os.path.join(os.environ['XDG_STATE_HOME'], 'aime.log'))
            cands.append(os.path.join(home, '.var', 'app', APP_ID, '.local', 'state', 'aime.log'))
            cands.append(os.path.join(home, '.local', 'state', 'aime.log'))
            for path in cands:
                if os.path.isfile(path):
                    lines = open(path, errors='replace').read().splitlines()
                    return '\n'.join(lines[-80:]) or '(log is empty)'
            return 'No AIME log yet at ' + cands[0]
        from localtime import localize_log_text
        if in_flatpak():
            self.s_info.setPlainText(localize_log_text(flatpak_log()))
            return
        def done(res, err): self.s_info.setPlainText(localize_log_text(res or str(err)))
        bg(lambda: subprocess.run(['journalctl', '--user', '-u', 'aime', '-n', '80', '--no-pager'], capture_output=True, text=True, timeout=10).stdout, done)

    def check_deps(self):
        def done(res, err):
            if err: self.s_info.setPlainText(str(err)); return
            st, plan = res['status'], res['plan']
            self.s_info.setPlainText(json.dumps(st, indent=2) + '\n\nMissing / proposed steps:\n' + ('\n'.join(f"- {s['dep']}: {s['cmd']}" + ('   [needs root - approve below]' if s.get('root') else '') for s in plan) or '(nothing missing)'))
            for s in plan:
                if s.get('root') and s.get('cmd') == 'install-ollama':
                    code, out = self._run_setup_verb('install-ollama')
                    self.s_info.appendPlainText('\n' + (out or ('installed' if code == 0 else 'install-ollama failed')))
        bg(lambda: http('GET', '/api/deps', timeout=15), done)

    # ---- polling
    def _arm_poll(self, ms):
        self._poll_ms = ms
        if self.isMinimized() or not self.isVisible():
            self.timer.stop()
            return
        if self.timer.interval() != ms:
            self.timer.setInterval(ms)
        if not self.timer.isActive():
            self.timer.start(ms)

    def showEvent(self, ev):
        super().showEvent(ev)
        if hasattr(self, 'timer'):
            self._arm_poll(getattr(self, '_poll_ms', 2000))

    def hideEvent(self, ev):
        super().hideEvent(ev)
        if hasattr(self, 'timer'):
            self.timer.stop()

    def changeEvent(self, ev):
        super().changeEvent(ev)
        if ev.type() == QEvent.Type.WindowStateChange and hasattr(self, 'timer'):
            self._arm_poll(getattr(self, '_poll_ms', 2000))

    def poll(self):
        if self.busy_poll: return
        self.busy_poll = True
        def go():
            out = {}
            for k, p in (('status', '/api/status'), ('jobs', '/api/jobs'), ('projects', '/api/projects'), ('models', '/api/models'), ('root', '/api/root-requests')):
                try: out[k] = http('GET', p, timeout=4)
                except Exception: out[k] = None
            return out
        bg(go, self.on_poll)

    def on_poll(self, res, err):
        self.busy_poll = False
        self._arm_poll(poll_interval_ms(poll_is_active(res, bool(self.streams))))
        if isinstance(res, dict) and isinstance(res.get('status'), dict):
            self._apply_peer_book(res['status'])
        fp = poll_fingerprint(res)
        if fp is not None and fp == getattr(self, '_poll_fp', None):
            return
        self._poll_fp = fp
        if err or not res or res.get('status') is None:
            self.statusBar().showMessage('⚠️ AIME service not reachable on ' + API)
            # 2.9.5: one slow or failed poll must not make the app stop and restart a working server (that killed the
            # daemon, exit 137, while a long Security Lab turn was running). Only restart after several failures in a row.
            self._poll_fails = getattr(self, '_poll_fails', 0) + 1
            if self._poll_fails >= 4 and not getattr(self, '_tried', False): self._tried = True; bg(ensure_service, lambda r, e: self.poll())
            return
        self._poll_fails = 0
        self._tried = False
        st = res['status']; self.status = st; me = st.get('self', {})
        self.jobs = [j for j in (res.get('jobs') or []) if isinstance(j, dict)]
        self.projects = [p for p in (res.get('projects') or []) if isinstance(p, dict)]
        self.models = [m for m in (res.get('models') or []) if isinstance(m, dict)]
        names = [f"{m['provider']}/{m['model']}" for m in self.models if '-aime:' not in m['model'] and not m.get('visionOnly')]
        if names != getattr(self, '_names', None):
            self._names = names
            for cb in (self.pj_model,): cb.clear(); cb.addItems([AUTO] + names)
            cur = self.c_model.currentText(); self.c_model.clear(); self.c_model.addItems([AUTO] + names)
            if cur and not self._want_home_auto(): self.c_model.setCurrentText(cur)
            elif self.c_model.findText(AUTO) >= 0: self.c_model.setCurrentText(AUTO)
            if hasattr(self, 'tools_page'): self.tools_page.refresh()
        pn = [p['name'] for p in self.projects]
        if pn != getattr(self, '_pn', None):
            self._pn = pn; cur = self.c_proj.currentText(); self.c_proj.blockSignals(True); self.c_proj.clear(); self.c_proj.addItems(pn); self.c_proj.setCurrentText(cur or 'scratch'); self.c_proj.blockSignals(False)
            self.pl.blockSignals(True); self.pl.clear(); self.pl.addItems(pn); self.pl.blockSignals(False)
            self.pj_run.clear(); self.pj_run.addItems(['auto', 'local'] + [p['name'] for p in st.get('peers', [])])
        active_now = [j for j in self.jobs if j['status'] in ('running', 'pending')]
        self.note_work(bool(active_now) or bool(self.streams))
        self.sync_project_model()
        from localtime import format_duration, format_local
        def job_clock(job):
            start = job.get('started')
            end = job.get('ended')
            started = format_local(start) if start else ''
            ended = format_local(end) if end else ''
            duration = format_duration(start, end) if end else (format_duration(start, now_ms=time.time() * 1000) if start else '')
            return started, ended, duration
        resize = not getattr(self, '_tables_sized', False)
        fill(self.jt, [(str(j.get('id') or '')[:8], j.get('project'), ('waiting for you' if j.get('awaiting') else (j.get('status') or '')), *job_clock(j), j.get('assignment') or j.get('node') or '', model_name(j.get('model')), str(j.get('task') or '')[:70]) for j in self.jobs], resize)
        now_seen = format_local()
        fill(self.pt, [(f"{me.get('name')} (this machine)", API, me.get('ramAvailGB'), me.get('vramFreeGB'), len(me.get('models', [])), busy_count(me.get('busy', 0)), me.get('load', ''), now_seen)] + [(p['name'], p.get('url', ''), p.get('ramAvailGB'), p.get('vramFreeGB'), len(p.get('models', [])), busy_count(p.get('busy', 0)), p.get('load', ''), format_local(p.get('seen')) if p.get('seen') else '') for p in st.get('peers', [])], resize)
        self._tables_sized = True
        self.update_planbar()
        active = [j for j in self.jobs if j['status'] in ('running', 'pending')]
        if self.jv and self.jv.shell:
            self.jv.set_busy(bool(active) or bool(self.streams)); self.jv.models_page.refresh(); self.jv.memory_page.refresh()
        hw_text = ((me.get('hardware') or {}).get('text')) or ''
        if hw_text:
            if hasattr(self, 'hw_text'): self.hw_text.setText(hw_text)
            if hasattr(self, 'about_hw'): self.about_hw.setText(hw_text)
        self.statusBar().showMessage(f"● aime.service up · {me.get('name')} · free RAM {me.get('ramAvailGB')} GB · {len(active)} active job(s) · {len(st.get('peers', []))} peer(s)")
        hint = any(j.get('zramHint') for j in self.jobs)
        self.zram_bar.setVisible(bool(hint))
        if hint:
            import zramhint
            self.zram_btn.setText('Compressed memory' if zramhint.on_os() else 'Show the zram command')
        self._offer_memory(self.jobs)
        def remember(**fields):
            append_audit(fields.get('source'), fields.get('feature'), fields.get('action'), fields.get('why'), fields.get('outcome'))
        pending_list = note_root_requests(res.get('root') or [], int(time.time() * 1000), remember)
        pending = {r['id']: r for r in pending_list}
        for rid, r in pending.items():
            if rid not in self.shown_root:
                self.shown_root.add(rid)
                self.notify('AIME has a request waiting', f"Job {str(r.get('job') or '')[:8]} filed: {r.get('command', '')[:120]}\nOpen the banner in AIME to review it. AIME will not ask for a password until you do.")
        self.root_waiting = pending; n = len(pending)
        self.banner.setVisible(n > 0); self.banner.setText(f"🔐 {n} root request{'s' if n != 1 else ''} in the queue - click to review (no password until you approve one)")
        if self.jv and self.jv.shell: self.jv.shell.set_badge('chat', ' 🔐' if n else '')
        else: self.tabs.setTabText(0, 'Chat 🔐' if n else 'Chat')
        if not self.reattached:                # reopening during a job: show it instead of an empty chat
            self.reattached = True; act = next((j for j in self.jobs if j['status'] in ('running', 'pending')), None)
            if act and not self.streams: self.send(f"status {act['id'][:8]}", show_user=False)

    def sync_project_model(self):
        if self._want_home_auto():
            self._apply_home_auto()
            return
        p = next((p for p in self.projects if p['name'] == self.project()), None)
        if p and not self.c_model.view().isVisible():
            m = p.get('model') or {}; t = AUTO if m.get('provider') == 'auto' else f"{m.get('provider')}/{m.get('model')}"
            if self.c_model.findText(t) >= 0 and not self._want_home_auto():
                self.c_model.blockSignals(True)
                self.c_model.setCurrentText(t)
                self.c_model.blockSignals(False)

    def update_planbar(self):
        pend = next((j for j in self.jobs if j['status'] == 'pending'), None); run = next((j for j in self.jobs if j['status'] == 'running'), None)
        j = pend or run; aw = bool(pend and pend.get('awaiting'))
        self.b_go.setEnabled(bool(pend)); self.b_dl.setEnabled(aw); self.p_which.setEnabled(aw); self.b_ex.setEnabled(bool(pend)); self.p_excl.setEnabled(bool(pend)); self.b_stop.setEnabled(bool(j)); self.b_status.setEnabled(bool(j))
        if aw:
            sug = (pend['awaiting'] or {}).get('suggestions', [])
            if [self.p_which.itemText(i) for i in range(self.p_which.count())] != sug: self.p_which.clear(); self.p_which.addItems(sug)
            self.p_label.setText(f"⏸ Job {pend['id'][:8]} is waiting for you: Go (installed models), Download a suggestion, Exclude a model, or STOP")
        else:
            if self.p_which.count(): self.p_which.clear()
            if pend: self.p_label.setText(f"⏳ Job {pend['id'][:8]} starts after the pause - STOP cancels, Exclude re-plans")
            elif run: self.p_label.setText(f"▶ Job {run['id'][:8]} running on {run.get('node')} ({(run.get('model') or {}).get('model', '')})")
            else: self.p_label.setText('No active job')
        self.p_which.setVisible(bool(aw and self.p_which.count()))
        mcfg = {}
        try: mcfg = read_cfg().get('memoryFree') or {}
        except Exception: mcfg = {}
        self.b_mem.setVisible(bool(mcfg.get('enabled') and pend and pend.get('memory') and (mcfg.get('mode') or 'ask') != 'auto'))

    def _memory_cfg(self):
        try: return read_cfg().get('memoryFree') or {}
        except Exception: return {}

    def _offer_memory(self, jobs):
        cfg = self._memory_cfg()
        if not cfg.get('enabled') or (cfg.get('mode') or 'ask') != 'auto':
            return
        for job in jobs or []:
            if not job.get('memory') or job.get('id') in self._mem_offered:
                continue
            self._mem_offered.add(job.get('id'))
            self._free_for_job(job, 'auto')

    def free_memory_clicked(self):
        cfg = self._memory_cfg()
        if not cfg.get('enabled'):
            return
        job = next((j for j in self.jobs if j.get('memory')), None)
        if job:
            self._free_for_job(job, cfg.get('mode') or 'ask')

    def _free_for_job(self, job, mode):
        import freemem
        try: http('POST', '/api/unload', {'keep': ''})
        except Exception: pass
        apps = freemem.list_apps()
        mem = job.get('memory') or {}
        need = int(float(mem.get('needGB') or 0) * 1024 ** 3)
        have = max(int(float(mem.get('haveGB') or 0) * 1024 ** 3), freemem.mem_available_bytes())
        picked = freemem.plan(apps, need, have)['apps']
        shown = apps[:8]
        if mode == 'auto':
            self._close_and_tell(picked)
            return
        d = QDialog(self); d.setWindowTitle('Free up memory'); v = QVBoxLayout(d)
        note = QLabel('These are your apps using the most memory. AIME already unloaded its other models. Checked apps will be asked to quit. Nothing is force-closed.')
        note.setWordWrap(True); v.addWidget(note)
        want = {a['name'] for a in picked}
        boxes = []
        for app in shown:
            gb = app['rss'] / (1024 ** 3)
            box = QCheckBox(f"{app['name']}  (frees {gb:.1f} GB)")
            box.setChecked(app['name'] in want); boxes.append((box, app)); v.addWidget(box)
        if not shown:
            v.addWidget(QLabel('No other apps of yours are using enough memory to close.'))
        buttons = QHBoxLayout(); go = QPushButton('Close checked'); cancel = QPushButton('Leave them open')
        buttons.addWidget(go); buttons.addWidget(cancel); v.addLayout(buttons)
        chosen = []
        def accept():
            chosen.extend(app for box, app in boxes if box.isChecked()); d.accept()
        go.clicked.connect(accept); cancel.clicked.connect(d.reject)
        if d.exec():
            self._close_and_tell(chosen)

    def _close_and_tell(self, apps):
        import freemem
        if not apps:
            self.statusBar().showMessage('No apps were closed. If the model still does not fit, pick a smaller one.', 8000)
            return
        def finish(closed, err):
            if err:
                self.statusBar().showMessage('Could not ask those apps to quit.', 8000); return
            names = ', '.join(c['name'] for c in (closed or [])) or 'nothing'
            self.statusBar().showMessage('Asked to quit: ' + names, 8000)
            if self.tray: self.tray.showMessage('AIME', 'Asked to quit: ' + names)
        bg(lambda: freemem.close_apps(apps), finish)

    def start_hardware_check(self):
        if QMessageBox.question(self, 'AIME', 'Run the hardware check? It takes several minutes, loads the smallest installed model, and stops if the CPU or GPU gets too hot. Nothing needs a password.') != QMessageBox.StandardButton.Yes:
            return
        def done(res, err):
            # 2.0: say so in a window. The status bar is hidden in JARVIS Mode, so a Yes used to show nothing.
            if err:
                QMessageBox.warning(self, 'AIME', 'The hardware check did not start:\n' + str(err)[:300]); return
            msg = (res or {}).get('message') or (res or {}).get('status') or 'started'
            self.statusBar().showMessage('Hardware check ' + str(msg)[:120], 8000)
            QMessageBox.information(self, 'AIME', 'Hardware check ' + str(msg)[:200] + '.\nIt runs in the background and stops if the CPU or GPU gets too hot. Temperatures are written to the AIME data folder.')
        bg(lambda: http('POST', '/api/hardware/check', {}), done)

    def maybe_offer_setup(self):
        """Mention setup. Do not open a window: that window can lead to a password prompt."""
        if os.environ.get('QT_QPA_PLATFORM') == 'offscreen' or os.environ.get('AIME_GUI_SCRIPT') or os.environ.get('AIME_SKIP_SETUP') == '1':
            return
        marker = os.path.join(os.path.dirname(CONFIG), 'setup-offered')
        if os.path.exists(marker):
            return
        try:
            os.makedirs(os.path.dirname(marker), exist_ok=True)
            open(marker, 'a').close()
        except OSError:
            pass
        self.statusBar().showMessage('Setup is in Settings. AIME will not ask for a password until you open it.')

    def offer_setup(self):
        import setupflow
        folder = os.path.dirname(CONFIG)
        try:
            os.makedirs(folder, exist_ok=True)
            open(os.path.join(folder, 'setup-offered'), 'a').close()
        except OSError:
            pass
        setupflow.offer(self, self._run_setup_verb)

    def _run_setup_verb(self, verb):
        from hosthelper import ensure_host_helper, install_purpose
        if verb == 'helper' or not helper_present():
            try:
                def run(argv):
                    purpose = install_purpose(argv[2]) if len(argv) >= 3 and argv[0] == '/bin/sh' else purpose_for_helper('helper')
                    return run_privileged(argv, user_action=True, purpose=purpose)
                if not ensure_host_helper(run, present=helper_present, in_flatpak=in_flatpak()):
                    return 1, 'The host helper was not installed.'
            except Exception as exc:
                return 1, str(exc)
            if verb == 'helper':
                return 0, 'Host helper is installed.'
        purpose = purpose_for_helper(verb, action=HELPER + ' ' + verb)
        code, out = run_privileged([HELPER, verb], allow_remembered=True, user_action=True, purpose=purpose)
        try:
            import privsession
            privsession.wipe_if_job_done()
        except Exception:
            pass
        return code, out

    def open_zram(self):
        self.offer_setup()

    def review_root(self):
        if self.root_open or not self.root_waiting: return
        self.root_prompt(next(iter(self.root_waiting.values())))

    def root_prompt(self, req):
        self.root_open = True
        d = RootDialog(self, req); ok = d.exec() == QDialog.DialogCode.Accepted
        def report(status, code=None, out=''):
            if req.get('id'): bg(lambda: http('POST', f"/api/root-requests/{req['id']}/result", {'status': status, 'exit': code, 'output': out}))
        if not ok or not d.argv:
            report('denied')
            self.root_open = False
            return
        self.statusBar().showMessage('waiting for the password prompt…')
        def done(res, err):
            self.root_open = False
            if err: report('failed', None, str(err)); QMessageBox.warning(self, 'AIME', f'Could not run it: {err}'); return
            code, out = res; report('approved-ran' if code == 0 else 'failed', code, out)
            self.turns.append(self._turn('assistant', f"🔐 Approved root command `{req.get('command', '')}` finished with exit code {code}.\n\n```\n{out or '(no output)'}\n```")); self.render(); self.save()
            self.statusBar().showMessage(f'root command finished (exit {code})', 8000)
        bg(lambda: run_privileged(d.argv, user_action=True, purpose=d.purpose, confirmed=True), done)


def on_local(s, w):
    '''2.8.4: a second launch says "show" or "ask" (the Ask AIME launcher). Either way the one window comes up.'''
    if s is None: w.user_show(); return
    def got():
        data = bytes(s.readAll()).decode('ascii', 'ignore')
        if 'ask' in data: w.ask_focus()
        else: w.user_show()
    s.readyRead.connect(got)
    if s.bytesAvailable(): got()


def main():
    global DISP
    if os.geteuid() == 0: print('AIME refuses to run as root.', file=sys.stderr); sys.exit(1)
    import scale
    scale.apply_desktop_scale()   # before QApplication, so a restart follows the current KDE scale
    os.environ.setdefault('RESOURCE_NAME', APP_ID)   # 2.0: X11 WM_CLASS = app id, so KDE shows the AIME icon
    sys.excepthook = lambda t, v, tb: __import__('traceback').print_exception(t, v, tb)   # 2.8.2: a bug in one dialog never closes AIME
    app = QApplication(sys.argv); app.setApplicationName('AIME'); app.setDesktopFileName(APP_ID); DISP = Dispatcher()
    name = f'aime-gui-{os.getuid()}'
    if not os.environ.get('AIME_GUI_NOSINGLE'):          # one window only: launching again just shows the existing one (a user action)
        sock = QLocalSocket(); sock.connectToServer(name)
        if sock.waitForConnected(500): sock.write(b'ask' if '--ask' in sys.argv else b'show'); sock.waitForBytesWritten(500); sys.exit(0)
        QLocalServer.removeServer(name)
    f = app.font(); f.setFamilies([f.family(), 'Noto Color Emoji', 'Symbola']); app.setFont(f)      # emoji in progress lines / plan
    fallback = next((p for p in (os.path.join(HERE, '..', 'assets', 'icons', 'hicolor', '256x256', 'apps', APP_ID + '.png'), os.path.expanduser(f'~/.local/share/icons/hicolor/256x256/apps/{APP_ID}.png')) if os.path.exists(p)), '')
    icon = QIcon(fallback) if fallback else QIcon.fromTheme(APP_ID)   # 2.0: bundled icon first
    if icon.isNull(): icon = QIcon.fromTheme(APP_ID)
    app.setWindowIcon(icon)
    if not ensure_service():
        if in_flatpak():
            QMessageBox.warning(None, 'AIME', 'AIME could not start its service on this computer.\nQuit AIME and open it again.')
        else:
            QMessageBox.warning(None, 'AIME', 'aime.service is not running and could not be started.\nTry: systemctl --user start aime')
    w = Main(); w.setWindowIcon(icon)
    def shutdown(*_):                                          # never leave the voice worker or its audio player behind
        try:
            if w.jv: w.jv.voice_stop()
        except Exception: pass
        try:
            import privsession
            privsession.wipe()
        except Exception:
            pass
    app.aboutToQuit.connect(shutdown); atexit.register(shutdown)
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP): signal.signal(sig, lambda *_: app.quit())
    install_signal_wakeup(app)
    if not os.environ.get('AIME_GUI_NOSINGLE'):
        srv = QLocalServer(); srv.listen(name); srv.newConnection.connect(lambda: on_local(srv.nextPendingConnection(), w))
    if '--minimized' in sys.argv: w.showMinimized()
    else: w.show()
    if '--ask' in sys.argv: QTimer.singleShot(900, w.ask_focus)
    sys.exit(app.exec())


if __name__ == '__main__':
    harden_process()
    main()
