"""JARVIS voice wired into the GUI (offscreen Qt + synthetic audio, null speaker). Skips unless the voice components are installed.
env: AIME_VOICE_DIR (data dir with voice/venv, voices/, voice/whisper/)."""
import json, os, subprocess, sys, tempfile, threading, time, wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
DATA = os.environ.get('AIME_VOICE_DIR') or os.path.expanduser('~/.local/share/aime')
PY = os.path.join(DATA, 'voice', 'venv', 'bin', 'python')
try: import PyQt6  # noqa
except ImportError: print('SKIP jarvis voice gui test (PyQt6 not installed)'); sys.exit(0)
if not (os.path.exists(PY) and os.path.isdir(os.path.join(DATA, 'voices')) and os.path.exists(os.path.join(DATA, 'voice', 'whisper', 'ggml-tiny.en.bin'))):
    print('SKIP jarvis voice gui test (voice components not installed)'); sys.exit(0)
tmp = tempfile.mkdtemp(); os.makedirs(tmp + '/cfg')
voice = sorted(f for f in os.listdir(os.path.join(DATA, 'voices')) if f.endswith('.onnx'))[0]
subprocess.run([PY, '-c', f"""
import wave
from piper import PiperVoice
v = PiperVoice.load({os.path.join(DATA, 'voices', voice)!r})
with wave.open({tmp!r} + '/ask.wav', 'wb') as wf: v.synthesize_wav('Hello, can you tell me a joke?', wf)"""], check=True, capture_output=True)
os.environ.update(QT_QPA_PLATFORM='offscreen', AIME_GUI_NOSINGLE='1', AIME_CONFIG_DIR=tmp + '/cfg', XDG_DATA_HOME=tmp + '/data', AIME_VOICE_DIR=DATA, AIME_VOICE_TEST='1', AIME_VOICE_NULL_PLAY='1', AIME_VOICE_SAVE_TTS=tmp + '/tts.wav')
json.dump({'jarvis': {'features': {'wake': False}, 'voice': {'voice': voice[:-5], 'sttModel': 'tiny.en', 'bargeIn': True}}}, open(tmp + '/cfg/config.json', 'w'))

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        b = b'{}' if not self.path.startswith('/api/jobs') else b'[]'; self.send_response(200); self.send_header('content-length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        self.rfile.read(int(self.headers.get('content-length', 0))); self.send_response(200); self.send_header('content-type', 'text/event-stream'); self.end_headers()
        for w in 'Sure. Why did the programmer quit? Because he did not get arrays. '.split(' '):
            self.wfile.write(('data: ' + json.dumps({'choices': [{'delta': {'content': w + ' '}}]}) + '\n\n').encode()); self.wfile.flush(); time.sleep(0.05)
        self.wfile.write(b'data: [DONE]\n\n')
srv = ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
os.environ['AIME_URL'] = f'http://127.0.0.1:{srv.server_port}'
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'desktop'))
import aime_gui
from PyQt6.QtWidgets import QApplication
aime_gui.ensure_service = lambda: True
aime_gui.API = os.environ['AIME_URL']
_orig = aime_gui.http
aime_gui.http = lambda m, p, b=None, timeout=5: {} if p != '/api/jobs' else []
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

w = aime_gui.Main(); w.show(); pump(0.5)
w.jv_toggle.setChecked(True); pump(0.5); rt = w.jv
ok(rt.voice is None, 'voice engine is not running while the Voice toggle is off (no worker process)')
ok(rt.set_voice_feature(True) is True and rt.voice is not None and rt.voice.running(), 'turning Voice on starts the worker (nothing to install: components present)')
ready = []; rt.voice.ready.connect(lambda: ready.append(1))
ok(pump(30, lambda: bool(ready)) and rt.voice.running(), 'worker process running and ready')
time.sleep(1.5); pump(1.0)
ok(not rt.mic_live, 'microphone closed while idle (wake word off)')
seen = []; rt.voice.state.connect(lambda s: seen.append(s)); mics = []; rt.voice.mic.connect(lambda m: mics.append(m)); tts = []; rt.voice.speaking.connect(lambda m: tts.append(m))
rt.talk_toggle(); ok(pump(10, lambda: rt.mic_live), 'talk hotkey action opens the microphone and shows MIC LIVE')
ok(pump(5, lambda: rt.listening) and rt.shell.orb.state == 'listening', 'orb shows listening')
rt.voice._send(cmd='inject', wav=tmp + '/ask.wav')
ok(pump(40, lambda: any(t['role'] == 'user' and 'joke' in t['text'].lower() for t in w.turns)), 'speech became a chat message: ' + str([t['text'] for t in w.turns if t['role'] == 'user']))
ok(pump(40, lambda: True in tts), 'the reply is spoken')
ok(pump(40, lambda: tts and tts[-1] is False and os.path.exists(tmp + '/tts.wav')), 'speech finished')
ok(pump(5, lambda: not rt.mic_live), 'microphone closes when done')
rt.set_muted(True); w.send('another one'); pump(3); n = len(tts)
ok(len(tts) == n and rt.captions_active(), 'muted: no speech, captions on')
spawned = int(rt.voice.proc.processId()) if rt.voice and rt.voice.proc else 0
rt.set_voice_feature(False); pump(1)
ok(rt.voice is None and rt.j['features']['voice'] is False, 'turning Voice off stops the worker')
def _alive(pid):
    if not pid: return False
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True
ok(spawned > 0 and not _alive(spawned), 'the voice worker this test started has exited')
w.jv_toggle.setChecked(False); pump(0.5)
sys.exit(1 if fails else 0)
