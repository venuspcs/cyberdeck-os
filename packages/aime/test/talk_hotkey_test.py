"""Talk and type-to-AIME must not share one KWin callback. Mic gain must tame a slammed input."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'desktop'))
from jarvis.hotkey_script import shortcut_scripts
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
sys.exit(1 if fails else 0)
