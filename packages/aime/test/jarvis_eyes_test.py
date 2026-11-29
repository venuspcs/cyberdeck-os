"""Eyes and hands (offscreen Qt, stub Ollama, fake screenshot, recording input backend). Needs PyQt6 only; skips without it."""
import base64, json, os, subprocess, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
try: import PyQt6  # noqa
except ImportError: print('SKIP jarvis eyes test (PyQt6 not installed)'); sys.exit(0)
tmp = tempfile.mkdtemp(); os.makedirs(tmp + '/cfg')
from PyQt6.QtGui import QImage, QColor
img = QImage(200, 120, QImage.Format.Format_RGB32); img.fill(QColor('#123456')); img.save(tmp + '/fake.png')
stub = {'models': [], 'pulls': [], 'chats': [], 'unloads': []}
class O(BaseHTTPRequestHandler):                            # stand-in for Ollama: tags, show, pull, chat, ps, generate
    def log_message(self, *a): pass
    def j(self, o): b = json.dumps(o).encode(); self.send_response(200); self.send_header('content-length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path == '/api/tags': return self.j({'models': [{'name': m, 'size': 1_700_000_000} for m in stub['models']]})
        if self.path == '/api/ps': return self.j({'models': []})
        self.j({})
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get('content-length', 0))) or b'{}')
        if self.path == '/api/show': return self.j({'capabilities': ['completion', 'vision'] if 'moondream' in body['model'] else ['completion'], 'details': {'families': ['llama']}})
        if self.path == '/api/pull':
            stub['pulls'].append(body['model']); stub['models'].append(body['model'])
            self.send_response(200); self.end_headers()
            for st, c in (('pulling manifest', None), ('downloading', 50), ('downloading', 100), ('success', None)): self.wfile.write((json.dumps({'status': st, 'total': 100 if c else None, 'completed': c}) + '\n').encode()); self.wfile.flush()
            return
        if self.path == '/api/chat': stub['chats'].append(body); return self.j({'message': {'content': 'A terminal window showing the text "build passed".'}})
        if self.path == '/api/generate': stub['unloads'].append(body['model']); return self.j({})
        self.j({})
ol = ThreadingHTTPServer(('127.0.0.1', 0), O); threading.Thread(target=ol.serve_forever, daemon=True).start()
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self): b = b'{}' if not self.path.startswith('/api/jobs') else b'[]'; self.send_response(200); self.send_header('content-length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        self.rfile.read(int(self.headers.get('content-length', 0))); self.send_response(200); self.send_header('content-type', 'text/event-stream'); self.end_headers(); self.wfile.write(b'data: {"choices":[{"delta":{"content":"model reply"}}]}\n\ndata: [DONE]\n\n')
srv = ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
os.environ.update(QT_QPA_PLATFORM='offscreen', AIME_GUI_NOSINGLE='1', AIME_CONFIG_DIR=tmp + '/cfg', XDG_DATA_HOME=tmp + '/data', AIME_URL=f'http://127.0.0.1:{srv.server_port}', AIME_OLLAMA_URL=f'http://127.0.0.1:{ol.server_port}',
                  AIME_EYES_FAKE_IMAGE=tmp + '/fake.png', AIME_CONTROL_FAKE=tmp + '/acts.jsonl')
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'desktop'))
import aime_gui
from PyQt6.QtWidgets import QApplication
aime_gui.ensure_service = lambda: True; aime_gui.API = os.environ['AIME_URL']; aime_gui.http = lambda m, p, b=None, timeout=5: {} if p != '/api/jobs' else []
app = QApplication([]); aime_gui.DISP = aime_gui.Dispatcher()
fails = 0
def ok(c, m):
    global fails
    print(('ok   ' if c else 'FAIL ') + m); fails += 0 if c else 1
def pump(secs, cond=None):
    t = time.time()
    while time.time() - t < secs:
        app.processEvents(); time.sleep(0.02)
        if cond and cond(): return True
    return bool(cond and cond())
def last(): return [t for t in w.turns if t['role'] == 'assistant'][-1]['text']
def acts(): return [json.loads(l) for l in open(tmp + '/acts.jsonl')] if os.path.exists(tmp + '/acts.jsonl') else []
def shots(): d = tmp + '/data/aime/eyes'; return os.listdir(d) if os.path.isdir(d) else []

w = aime_gui.Main(); w.show(); pump(0.5); w.jv_toggle.setChecked(True); pump(0.5); rt = w.jv
from jarvis.eyes import vision, capture, control, ui
vision.free_gb = lambda: 16.0
ok(rt.j['features']['vision'] is False and rt.j['features']['control'] is False, 'vision and control are off by default')
ok(rt.eyes is None, 'no eyes controller exists until it is needed')
w.send('look at my screen', True); pump(1)
ok('off' in last().lower() and not shots() and not stub['chats'], 'asking to look while vision is off: told it is off, no screenshot, no model call')
w.send('do: click 10,10', True); pump(1)
ok('off' in last().lower() and acts() == [], 'a control command while control is off does nothing')
# --- vision plan and consent
rt.set_vision_feature(True); ok(pump(10, lambda: 'download' in last().lower()), 'turning vision on posts a plan that asks for a "download" reply: ' + last()[:90].replace('\n', ' '))
ok(stub['pulls'] == [] and 'moondream' in last(), 'nothing was downloaded yet; moondream suggested')
w.send('something else entirely', True); pump(1); ok(stub['pulls'] == [], 'an unrelated message does not count as consent')
rt.eyes_ctl().look_plan(); pump(5, lambda: 'download' in last().lower())
w.send('download', True); ok(pump(15, lambda: stub['pulls'] == ['moondream']) and pump(10, lambda: 'installed' in last()), 'after the user says download, the model is pulled: ' + last()[:60])
ok(rt.j['vision']['model'] == 'moondream', 'the pulled model is remembered')
# --- look at the screen
w.send('what is on my screen?', True); ok(pump(20, lambda: 'build passed' in last()), 'screen described by the vision model: ' + last()[:80].replace('\n', ' '))
c = stub['chats'][-1]; ok(c['model'] == 'moondream' and c['keep_alive'] == 0, 'model is unloaded right after the question (keep_alive 0)')
ok(any('images' in m for m in c['messages']) and 'screen' in c['messages'][-1]['content'].lower(), 'the picture and the question were sent')
ok(pump(3, lambda: not shots()), 'the screenshot was deleted after it was described')
ok(not rt.eyes_busy and not rt.shell.eye_dot.isVisible(), 'the LOOKING indicator is off again')
pump(8, lambda: not rt.speaking); rt.set_eyes_busy(True); ok(rt.shell.eye_dot.isVisible() and rt.state_name == 'thinking', 'indicator and orb show while looking'); rt.set_eyes_busy(False)
# --- region, keep, memory guard
rt.j['vision']['region'] = '20,10,100,60'; n = len(stub['chats']); w.send('describe my screen', True); pump(20, lambda: len(stub['chats']) > n)
sent = QImage.fromData(base64.b64decode(stub['chats'][-1]['messages'][-1]['images'][0])); ok((sent.width(), sent.height()) == (100, 60), f'only the chosen region is sent ({sent.width()}x{sent.height()})')
rt.j['vision']['region'] = 'full'; rt.j['vision']['keep'] = True; w.send('look at my screen', True); pump(20, lambda: 'Screenshot kept' in last()); ok(len(shots()) == 1 and (os.stat(tmp + '/data/aime/eyes/' + shots()[0]).st_mode & 0o077) == 0, 'keep screenshots: kept, private (0600)')
rt.j['vision']['keep'] = False; [capture.wipe(tmp + '/data/aime/eyes/' + f) for f in shots()]
vision.free_gb = lambda: 1.0; n = len(stub['chats']); w.send('look at my screen', True); ok(pump(20, lambda: 'not enough free memory' in last()) and len(stub['chats']) == n, 'low free memory: refuses politely, does not load the model'); vision.free_gb = lambda: 16.0
ok(not shots(), 'no screenshot left behind after an error')
p = capture.grab(); capture.prepare(p, (0, 0, 50, 40)); im = QImage(p); ok((im.width(), im.height()) == (50, 40), 'region crop works'); capture.wipe(p)
# --- control
ctl = rt.eyes_ctl(); ctl.confirm_control = lambda: False
ok(rt.set_control_feature(True) is False and rt.j['features']['control'] is False and not rt.shell.ctl_dot.isVisible(), 'declining the confirmation keeps control off')
ctl.confirm_control = lambda: True
ok(rt.set_control_feature(True) is True and rt.shell.ctl_dot.isVisible(), 'control on after explicit confirmation; CONTROL ENABLED marker shown')
asked = []; ctl.gate.ask = lambda a, text, b, note: (asked.append(text), False)[1]
w.send('do: click 400,300', True); pump(1); ok(len(asked) == 1 and acts() == [] and 'denied' in last().lower(), 'denied: nothing is done (' + asked[0] + ')')
ctl.gate.ask = lambda a, text, b, note: (asked.append(text), True)[1]
w.send('do: click 400,300', True); pump(1); ok(acts() == [{'do': 'click', 'x': 400, 'y': 300}] and 'Done' in last(), 'approved: the click is performed')
w.send('do: type my secret text', True); pump(1); w.send('do: press ctrl+s', True); pump(1); w.send('do: scroll down 2', True); pump(1)
ok([a['do'] for a in acts()] == ['click', 'type', 'key', 'scroll'], 'type, key and scroll go through the same approval: ' + str([a['do'] for a in acts()]))
n = len(asked); w.send('do: launch the missiles', True); pump(1); ok(len(asked) == n and 'did not understand' in last(), 'unknown commands are not guessed at and not run')
w.send('do you know python?', True); pump(1); ok(len(asked) == n and 'model reply' in last(), 'ordinary chat that starts with "do" still goes to the model')
log = open(control.log_path()).read(); ok('denied' in log and 'approved' in log and 'my secret text' not in log and 'type 14 chars' in log, 'every action is logged; typed text is logged by length only')
ok((os.stat(control.log_path()).st_mode & 0o077) == 0, 'the log is private (0600)')
real = os.geteuid; os.geteuid = lambda: 0; n = len(acts()); w.send('do: click 1,1', True); pump(1); os.geteuid = real
ok(len(acts()) == n and 'root' in last().lower(), 'refuses to control anything as root')
d = ui.ApprovalDialog(w, 'Click at (1, 2)', 'xdotool', 'note'); ok(not d.yes.isEnabled() and d.no.isDefault() and d.approved is False, 'approval window: Approve is not clickable at first, Deny is the default'); d.reject(); ok(d.approved is False, 'closing the window means deny')
rt.set_control_feature(False); w.send('do: click 5,5', True); pump(1); ok(len(acts()) == n and not rt.shell.ctl_dot.isVisible(), 'switching control off again takes effect immediately')
bad = [f for f in ('AIME_CONTROL_AUTO', 'AIME_APPROVE_ALL') if f in open(os.path.join(os.path.dirname(__file__), '..', 'desktop', 'jarvis', 'eyes', 'ui.py')).read() + open(os.path.join(os.path.dirname(__file__), '..', 'desktop', 'jarvis', 'eyes', 'control.py')).read()]
ok(not bad, 'there is no auto-approve switch anywhere')
# --- ydotool backend (Wayland): key codes, argv, selection (nothing is executed)
ok(control.ydotool_keys('ctrl+shift+s') == ['29:1', '42:1', '31:1', '31:0', '42:0', '29:0'] and control.ydotool_keys('f11') == ['87:1', '87:0'] and control.ydotool_keys('nonsense') is None, 'ydotool key combos map to the right key codes')
ok(control._argv({'do': 'type', 'text': 'hi'}, 'ydotool')[:2] == ['ydotool', 'type'] and control._argv({'do': 'key', 'combo': 'Return'}, 'ydotool') == ['ydotool', 'key', '28:1', '28:0'], 'ydotool commands are built as argument lists (no shell)')
_fake = os.environ.pop('AIME_CONTROL_FAKE'); _which, _sock = control.shutil.which, control.ydotool_socket
control.shutil.which = lambda n: '/usr/bin/' + n if n in ('ydotool', 'xdotool') else None; control.ydotool_socket = lambda: '/run/user/x/.ydotool_socket'; os.environ['DISPLAY'] = ':0'
ok(control.backend()[0] == 'ydotool', 'ydotool is preferred over xdotool when its socket is usable (native Wayland windows work)')
control.ydotool_socket = lambda: None; ok(control.backend()[0] == 'xdotool' and 'Wayland' in control.backend()[1], 'without the ydotool socket it falls back to xdotool and says what that cannot reach')
control.shutil.which = lambda n: None; ok(control.backend()[0] == '', 'with no tool it reports that it cannot act')
control.shutil.which, control.ydotool_socket = _which, _sock; os.environ['AIME_CONTROL_FAKE'] = _fake
w.jv_toggle.setChecked(False); pump(0.5)
sys.exit(1 if fails else 0)
