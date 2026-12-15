"""The /Voice D-Bus object exports only the three hotkey methods, and only to this user.
Runs inside its own private session bus (dbus-run-session); skipped when that is not installed."""
import os
import shutil
import subprocess
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
if os.environ.get('AIME_DBUS_CHILD') != '1':
    if not shutil.which('dbus-run-session') or not shutil.which('dbus-send'):
        print('skip hotkeys D-Bus (no dbus-run-session)'); sys.exit(0)
    env = dict(os.environ, AIME_DBUS_CHILD='1', QT_QPA_PLATFORM='offscreen')
    sys.exit(subprocess.call(['dbus-run-session', '--', sys.executable, os.path.abspath(__file__)], env=env, timeout=60))

sys.path.insert(0, os.path.join(HERE, '..', 'desktop'))
from PyQt6.QtCore import QCoreApplication, QTimer
from PyQt6.QtDBus import QDBusConnection
from jarvis import hotkeys

app = QCoreApplication(sys.argv[:1])
fails = 0
def ok(cond, msg):
    global fails
    print(('ok   ' if cond else 'FAIL ') + msg)
    fails += 0 if cond else 1

h = hotkeys.Hotkeys()
fired = []
h.talk.connect(lambda: fired.append('talk')); h.textbox.connect(lambda: fired.append('textbox')); h.eyes.connect(lambda: fired.append('eyes'))
h.start('', '', '')
ok(h.registered, 'the /Voice object is registered')

KWIN_STYLE = r'''
import sys
from PyQt6.QtCore import QCoreApplication
from PyQt6.QtDBus import QDBusConnection, QDBusMessage
app = QCoreApplication([])
m = QDBusMessage.createMethodCall('io.github.venuspcs.AIME', '/Voice', '', sys.argv[1])
r = QDBusConnection.sessionBus().call(m, timeout=5000)
print(r.type().name, r.errorName())
'''

out = {}
def calls():
    send = lambda iface, method: subprocess.run(['dbus-send', '--session', '--print-reply', '--dest=' + hotkeys.SERVICE, hotkeys.PATH, iface + '.' + method], capture_output=True, text=True, timeout=10)
    out['toggle'] = send(hotkeys.INTERFACE, 'toggleListen')
    out['eyes'] = send(hotkeys.INTERFACE, 'activateEyes')
    out['kwin'] = subprocess.run([sys.executable, '-c', KWIN_STYLE, 'showTextBox'], capture_output=True, text=True, timeout=20)
    out['delete'] = send('org.qtproject.Qt.QObject', 'deleteLater')
    out['delete2'] = send(hotkeys.INTERFACE, 'deleteLater')
    out['intro'] = send('org.freedesktop.DBus.Introspectable', 'Introspect')
    QTimer.singleShot(0, app.quit)
threading.Thread(target=calls, daemon=True).start()
QTimer.singleShot(40000, app.quit)
app.exec()
for _ in range(20): app.processEvents()

ok(out.get('toggle') and out['toggle'].returncode == 0 and 'talk' in fired, 'toggleListen still works for this user')
ok('eyes' in fired, 'activateEyes still works')
ok('textbox' in fired, 'a KWin-style call with no interface name still reaches showTextBox: %s' % (out.get('kwin').stdout.strip() if out.get('kwin') else ''))
ok(out.get('delete') and out['delete'].returncode != 0 and out['delete2'].returncode != 0, 'deleteLater and other QObject slots are not callable over D-Bus')
intro = out.get('intro').stdout if out.get('intro') else ''
ok('toggleListen' in intro and 'deleteLater' not in intro and 'org.qtproject.Qt.QObject' not in intro, 'introspection lists only the hotkey interface')
ok(not hotkeys.caller_allowed(QDBusConnection.sessionBus(), type('M', (), {'service': lambda self: ':1.1'})(), uid=os.getuid() + 1), 'a caller running as another user is refused')
before = list(fired)
class Msg:
    def service(self): return ':1.99999'
h.adaptor.toggleListen(Msg())
ok(fired == before and h.adaptor.refused >= 1, 'a call whose sender cannot be identified does nothing')
h.stop()
print('PASS hotkeys D-Bus' if not fails else 'FAIL hotkeys D-Bus')
sys.exit(1 if fails else 0)
