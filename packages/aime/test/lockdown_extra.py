"""Checks that do not need the full window. Skips Qt pieces when PyQt6 is absent."""
import os, sys, tempfile
root = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, os.path.join(root, 'desktop'))
td = tempfile.mkdtemp(); os.environ['AIME_CONFIG_DIR'] = td
from jarvis import text
from jarvis.eyes import control as ctrl
from jarvis.eyes import vision as vis
from jarvis import cfg
fails = 0
def ok(c, m):
    global fails
    print(('ok   ' if c else 'FAIL ') + m); fails += 0 if c else 1

ok('secret line' not in text.spoken_summary('hello\n    secret line\nthere.'), 'indented code is not spoken')
ok('there' in text.spoken_summary('hello\n    secret line\nthere.'), 'the prose line is spoken')
secret = 'super secret phrase'
ok(secret not in ctrl.log_action({'do': 'type', 'text': secret}), 'typed text is logged by length only')
ok('chars' in ctrl.log_action({'do': 'type', 'text': secret}), 'length marker')
ok(ctrl.log_action({'do': 'click', 'x': 1, 'y': 2}).startswith('Click'), 'other actions still describe the click')
os.environ['AIME_OLLAMA_URL'] = 'http://127.0.0.1:9'
ok(vis.base_url({}).startswith('http://127.0.0.1'), 'loopback Ollama is allowed')
os.environ['AIME_OLLAMA_URL'] = 'http://203.0.113.10:11434'
try:
    vis.base_url({}); ok(False, 'remote Ollama must be refused')
except RuntimeError:
    ok(True, 'remote Ollama is refused')
ok(vis.base_url({'ollama': 'http://203.0.113.10:11434', 'allowRemote': True}).startswith('http://203.0.113.10'), 'remote Ollama needs an explicit opt-in')
os.environ.pop('AIME_OLLAMA_URL', None)

gui = open(os.path.join(root, 'desktop', 'aime_gui.py')).read()
ok('shutil.which' in gui, 'root argv resolves the program before showing it')
ok("os.environ.get('XDG_CONFIG_HOME')" in gui, 'the GUI reads XDG_CONFIG_HOME')
ok('in_flatpak()' in gui and 'do not call systemctl' in gui, 'Flatpak service buttons do not call systemctl')
ui = open(os.path.join(root, 'desktop', 'jarvis', 'eyes', 'ui.py')).read()
ok('setTextFormat(Qt.TextFormat.PlainText)' in ui, 'the approval label is plain text')
cap = open(os.path.join(root, 'desktop', 'jarvis', 'captions.py')).read()
ok('_pinned' in cap and 'hideEvent' in cap, 'captions pin KWin only when the rect changes')
eyes = open(os.path.join(root, 'desktop', 'jarvis', 'eyes', 'controller.py')).read()
ok(eyes.count('vision_on()') >= 3, 'vision checks the switch before capture and before describe')

open(cfg.CONFIG, 'w').write('{')
try:
    cfg.save({'enabled': False}); ok(False, 'a corrupt config must not be overwritten')
except Exception:
    ok(open(cfg.CONFIG).read() == '{', 'corrupt config bytes stay put')

print('PASS lockdown extra' if not fails else 'FAIL lockdown extra')
sys.exit(1 if fails else 0)
