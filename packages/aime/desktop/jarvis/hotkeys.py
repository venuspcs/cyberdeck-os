"""Global hotkeys. Wayland gives apps no global key grabs, so a tiny KWin script owns the shortcuts and calls back into AIME over D-Bus
(session bus, as the user). KWin reports presses only, so the talk key is press-to-start / press-again-or-pause-to-stop.
Other desktops: the same keys work while an AIME window has focus; the tray and mini-window mic button always work."""
import os, shutil, subprocess
from PyQt6.QtCore import QObject, pyqtClassInfo, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QKeySequence
from PyQt6.QtDBus import QDBusAbstractAdaptor, QDBusConnection, QDBusMessage
from . import kwin
from .hotkey_script import LEGACY_SCRIPT, shortcut_scripts

SERVICE = 'io.github.venuspcs.AIME'; PATH = '/Voice'; INTERFACE = 'io.github.venuspcs.AIME.Voice'
# The only methods on the bus. Nothing else on the Hotkeys object (deleteLater and the rest) is exported.
EXPORTED = ('toggleListen', 'showTextBox', 'activateEyes')


def caller_allowed(bus, msg, uid=None):
    """True only when the D-Bus caller runs as this user. The session bus should already
    guarantee that; this is the check if a proxy or a shared bus ever lets someone else in."""
    try:
        reply = bus.interface().serviceUid(msg.service())
        return reply.isValid() and int(reply.value()) == (os.getuid() if uid is None else uid)
    except Exception:
        return False


@pyqtClassInfo('D-Bus Interface', INTERFACE)
class VoiceAdaptor(QDBusAbstractAdaptor):
    """Exports exactly the three hotkey methods. A call from another user is ignored."""

    def __init__(self, owner):
        super().__init__(owner); self.owner = owner; self.setAutoRelaySignals(False); self.refused = 0

    def _ok(self, msg):
        if caller_allowed(QDBusConnection.sessionBus(), msg): return True
        self.refused += 1; return False

    @pyqtSlot(QDBusMessage)
    def toggleListen(self, msg):
        if self._ok(msg): self.owner.talk.emit()

    @pyqtSlot(QDBusMessage)
    def showTextBox(self, msg):
        if self._ok(msg): self.owner.textbox.emit()

    @pyqtSlot(QDBusMessage)
    def activateEyes(self, msg):
        if self._ok(msg): self.owner.eyes.emit()


class Hotkeys(QObject):
    talk = pyqtSignal(); textbox = pyqtSignal(); eyes = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent); self.registered = False; self.loaded = False; self.script_names = []
        self.adaptor = VoiceAdaptor(self)

    # In-process callers (tray, mini window) use these directly. They are not on the bus.
    def toggleListen(self): self.talk.emit()

    def showTextBox(self): self.textbox.emit()

    def activateEyes(self): self.eyes.emit()

    def start(self, talk_seq, text_seq, eyes_seq=''):
        bus = QDBusConnection.sessionBus()
        if not self.registered and bus.isConnected():
            bus.registerService(SERVICE); self.registered = bus.registerObject(PATH, self, QDBusConnection.RegisterOption.ExportAdaptors)
        scripts = shortcut_scripts(talk_seq, text_seq, eyes_seq)
        kwin.unload_script(LEGACY_SCRIPT)
        for name, _js in scripts: kwin.unload_script(name)
        self.script_names = []
        for name, js in scripts:
            if kwin.load_script(name, js): self.script_names.append(name)
        self.loaded = bool(self.script_names)
        self.error = '' if self.loaded else (kwin.last_error or 'KWin did not load the shortcut scripts')
        self.conflicts = []
        if self.loaded:      # registerShortcut only sets a *default*; KDE keeps the key it stored earlier, so set the active key explicitly
            pairs = []
            if talk_seq: pairs.append(('AIME: talk', talk_seq))
            if text_seq: pairs.append(('AIME: type to AIME', text_seq))
            if eyes_seq: pairs.append(('AIME: eyes and hands', eyes_seq))
            for title, seq in pairs:
                c = set_global_key(title, seq)
                if c: self.conflicts.append(f'{seq} is already used by {c}')
        return self.loaded

    def stop(self):
        for name in list(self.script_names) + [LEGACY_SCRIPT]: kwin.unload_script(name)
        self.script_names = []; self.loaded = False
        if self.registered:
            bus = QDBusConnection.sessionBus(); bus.unregisterObject(PATH); bus.unregisterService(SERVICE); self.registered = False


def _key_int(seq):
    ks = QKeySequence(seq or '')
    return ks[0].toCombined() if ks.count() else 0


def set_global_key(title, seq):
    """Point KWin's global shortcut `title` at `seq` through kglobalaccel (session bus, as the user). Returns the name of another
    shortcut that already owns the key (and leaves ours unchanged), or ''."""
    if not shutil.which('busctl') or not kwin.available(): return ''
    k = _key_int(seq); bus = ['busctl', '--user', 'call', 'org.kde.kglobalaccel', '/kglobalaccel', 'org.kde.KGlobalAccel']
    try:
        if k:
            who = subprocess.run(bus + ['getGlobalShortcutsByKey', 'i', str(k)], capture_output=True, text=True, timeout=5).stdout.split('"')
            owners = [who[i] for i in range(1, len(who), 2)][::6] if len(who) > 1 else []
            mine = title in owners
            if owners and not mine: return owners[0]
        subprocess.run(bus + ['setForeignShortcut', 'asai', '4', 'kwin', title, 'KWin', title] + (['1', str(k)] if k else ['0']), capture_output=True, timeout=5)
    except Exception: pass
    return ''

