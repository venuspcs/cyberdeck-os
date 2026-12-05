"""JARVIS Mode behaviour test (offscreen Qt). Skips when PyQt6 is missing. Run: python3 test/jarvis_gui_test.py"""
import json, os, sys, tempfile
try:
    import PyQt6  # noqa
except ImportError:
    print('SKIP jarvis gui test (PyQt6 not installed)'); sys.exit(0)
os.environ.update(QT_QPA_PLATFORM='offscreen', AIME_GUI_NOSINGLE='1')
tmp = tempfile.mkdtemp(); os.environ['AIME_CONFIG_DIR'] = tmp + '/cfg'; os.environ['XDG_DATA_HOME'] = tmp + '/data'; os.makedirs(tmp + '/cfg')
json.dump({'jarvis': {'enabled': False}}, open(tmp + '/cfg/config.json', 'w'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'desktop'))
import aime_gui
from PyQt6.QtWidgets import QApplication
aime_gui.ensure_service = lambda: True
aime_gui.http = lambda *a, **k: {}
app = QApplication([]); aime_gui.DISP = aime_gui.Dispatcher()
fails = 0
def ok(c, m):
    global fails
    print(('ok   ' if c else 'FAIL ') + m); fails += 0 if c else 1
def pump(n=5):
    for _ in range(n): app.processEvents()
def cfgj(): return json.load(open(tmp + '/cfg/config.json')).get('jarvis', {})

from jarvis import cfg as jcfg
ok(jcfg.DEFAULTS['enabled'] is True, 'a new install starts Jarvis')
w = aime_gui.Main(); w.show(); pump()
heavy = ('jarvis.runtime', 'jarvis.orb', 'jarvis.mini', 'jarvis.captions', 'jarvis.theme')
ok(w.jv is None and not any(m in sys.modules for m in heavy), 'OFF: no JARVIS modules imported, no runtime')
ok(app.styleSheet() == '' and w.tabs.count() == 8 and w.centralWidget() is w.tabs, 'OFF: normal tabbed window, no theme')
from PyQt6.QtWidgets import QLabel
ok(any('against X rules' in lab.text() for lab in w.findChildren(QLabel)), 'X tab warns that automating the website can lock an account')
ok(any(w.tabs.tabText(i) == 'Local AI' for i in range(w.tabs.count())), 'Local AI tools tab is present')
ok(not [x for x in app.topLevelWidgets() if type(x).__name__ in ('MiniWindow', 'CaptionOverlay')], 'OFF: no mini/caption windows')

w.jv_toggle.setChecked(True); pump()
ok(w.jv is not None and w.jv.shell is not None and w.tabs.count() == 0 and w.centralWidget() is w.jv.shell, 'ON: two-pane shell replaces the tabs')
ok(w.jv.shell.keys == ['chat', 'projects', 'jobs', 'models', 'peers', 'x', 'tools', 'memory', 'settings', 'about'], 'ON: Home/Projects/Jobs/Models/Peers/X/Local AI/Memory/Settings/About pages')
ok(cfgj().get('enabled') is True, 'ON: choice persisted in config.json')
ok('QGroupBox' in app.styleSheet() and '#00ffcc' in app.styleSheet(), 'ON: HUD theme applied')
ok(w.jv.j['mini']['alwaysOnTop'] is False, 'mini window is not always-on-top by default')
ok(not w.jv.shell.orb.timer.isActive(), 'ON: idle orb stays still')
from PyQt6.QtGui import QFont
f = app.font(); f.setFamilies([f.family(), 'Noto Color Emoji', 'Symbola']); app.setFont(f); pump()
ok(w.sizeHint().width() < 1500, f'window size hint stays sane with emoji fallback fonts ({w.sizeHint().width()}px)')
w.jv.set_busy(True); pump(); ok(w.jv.shell.orb.state == 'thinking', 'orb thinking while a job runs')
w.jv.shell.orb._sync_timer(); pump()
orb = w.jv.shell.orb
ok(orb.timer.isActive() == bool(orb.isVisible() and not orb.reduced and not w.isMinimized()), 'orb timer follows thinking state without a clock race')
w.jv.set_listening(True); ok(w.jv.shell.orb.state == 'listening', 'orb listening state')
w.jv.set_listening(False); w.jv.feed_ai('Hello there, I am AIME.'); ok(w.jv.shell.orb.state == 'speaking', 'orb speaking while prose streams')
w.jv.set_busy(False)

w.jv_set('a11y.reducedMotion', True); ok(not w.jv.shell.orb.timer.isActive(), 'reduced motion stops the animation timer')
w.jv_set('a11y.reducedMotion', False)
w.jv_set('a11y.highContrast', True); ok('#000000' in app.styleSheet(), 'high contrast theme')
w.jv_set('a11y.highContrast', False)
w.jv.show_mini(); pump(); ok(w.jv.mini is not None and w.jv.mini.isVisible(), 'mini window opens on request')
ok(not (w.jv.mini.windowFlags() & aime_gui.Qt.WindowType.WindowStaysOnTopHint), 'mini window has no stay-on-top flag by default')
w.jv_set('mini.alwaysOnTop', True); pump(); ok(w.jv.mini.above and bool(w.jv.mini.windowFlags() & aime_gui.Qt.WindowType.WindowStaysOnTopHint), 'always-on-top is opt-in and applies live (offscreen: Qt flag; KDE Wayland: KWin pin)')
ok(w.jv.captions_active() is False, 'captions off while voice is not muted')
w.jv.set_muted(True); ok(w.jv.captions_active() is True, 'captions turn on automatically when voice is muted')
w.jv.new_turn(); w.jv.feed_ai('Here is my answer.'); pump(); ok(w.jv.captions.isVisible() and 'answer' in w.jv.captions.label.text(), 'captions show what AIME says')
from jarvis.text import speakable, pronounce
ok(speakable('🤔 Thinking (step 1)…\n✏️ Writing `a.py`\n\nDone: **ready**.') == 'Done: ready.', 'speakable() drops status lines and markdown')
ok(pronounce('Hi, I am AIME') == 'Hi, I am Amy', 'AIME is pronounced Amy')

w.jv_toggle.setChecked(False); pump(10)
ok(w.jv is None and w.tabs.count() == 8 and w.centralWidget() is w.tabs, 'OFF again: tabs restored')
ok(app.styleSheet() == '', 'OFF again: theme cleared')
ok(not [x for x in app.topLevelWidgets() if type(x).__name__ in ('MiniWindow', 'CaptionOverlay') and x.isVisible()], 'OFF again: mini/caption windows gone')
ok(cfgj().get('enabled') is False, 'OFF again: persisted')
ok(oct(os.stat(tmp + '/cfg/config.json').st_mode & 0o777) == '0o600', 'config.json stays 0600')
sys.exit(1 if fails else 0)
