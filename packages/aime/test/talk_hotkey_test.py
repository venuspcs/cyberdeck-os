"""Talk and type-to-AIME must not share one KWin callback. Mic gain must tame a slammed input."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'desktop'))
from jarvis.hotkey_script import shortcut_scripts
from jarvis.kwin import block_reason, qdbus
from jarvis.voice.worker import mic_gain_for

fails = 0
def ok(c, m):
    global fails
    print(('ok   ' if c else 'FAIL ') + m); fails += 0 if c else 1

scripts = dict(shortcut_scripts('Meta+Space', 'Ctrl+Alt+S'))
ok(set(scripts) == {'aime-hotkey-talk', 'aime-hotkey-type'}, 'talk and the text box are separate KWin scripts')
talk, box = scripts['aime-hotkey-talk'], scripts['aime-hotkey-type']
ok('toggleListen' in talk and 'showTextBox' not in talk, 'talk script only starts listening')
ok('showTextBox' in box and 'toggleListen' not in box, 'text script only opens the text box')
ok(talk.count('registerShortcut') == 1 and box.count('registerShortcut') == 1, 'each script registers one shortcut')
ok('io.github.venuspcs.AIME' in talk and '/Voice' in talk, 'the callback uses the owned bus name')
g = mic_gain_for(23968, 'auto')
ok(g < 0.1 and 400 < g * 23968 < 1200, f'a noise floor of 23968 is turned down (gain {g:.3f})')
ok(mic_gain_for(300, 'auto') == 1.0, 'a quiet mic is left alone')
ok(mic_gain_for(23968, '0.1') == 0.1, 'an explicit hot-mic gain is honored')
ok(block_reason(session='x11', platform='xcb', qdbus_path='/usr/bin/qdbus6') == '', 'Plasma X11 can register hotkeys')
ok(block_reason(session='wayland', platform='wayland', qdbus_path='/usr/bin/qdbus6') == '', 'Plasma Wayland still can')
ok('offscreen' in block_reason(session='x11', platform='offscreen', qdbus_path='/usr/bin/qdbus6'), 'offscreen tests do not touch KWin')
ok(block_reason(session='tty', platform='xcb', qdbus_path='/usr/bin/qdbus6').startswith('not a Plasma'), 'a non-Plasma session is skipped')
ok('qdbus' in block_reason(session='x11', platform='xcb', qdbus_path=''), 'a missing qdbus is reported')
os.environ['AIME_FLATPAK'] = '1'
bin = os.path.join(os.environ.get('TMPDIR') or '/tmp', 'aime-qdbus-test')
os.makedirs(bin, exist_ok=True)
shim = os.path.join(bin, 'qdbus6')
open(shim, 'w').write('#!/bin/sh\nexit 0\n')
os.chmod(shim, 0o755)
old = os.environ.get('PATH', '')
os.environ['PATH'] = bin + ':/usr/bin'
got = qdbus()
ok(got == shim, 'inside Flatpak qdbus() uses the app shim, not /usr/bin')
os.environ['PATH'] = '/usr/bin'
ok(qdbus() is None, 'inside Flatpak a host qdbus6 on /usr/bin is not used')
os.environ['PATH'] = old
ok(block_reason(session='wayland', platform='wayland', qdbus_path=shim, host='ok') == '', 'a reachable host qdbus is accepted')
ok(block_reason(session='wayland', platform='wayland', qdbus_path=shim, host='missing') == 'host has no qdbus6', 'a host without qdbus is named')
ok(block_reason(session='wayland', platform='wayland', qdbus_path='', host='unreachable') == 'sandbox cannot reach host', 'a sandbox that cannot call the host is named')
ok(block_reason(session='wayland', platform='wayland', qdbus_path=shim, host='unreachable') == 'sandbox cannot reach host', 'a failed host call is not reported as a missing qdbus')
os.environ.pop('AIME_FLATPAK', None)
sys.exit(1 if fails else 0)
