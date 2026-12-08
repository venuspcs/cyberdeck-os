"""Chat from the window must send the session token. A request without it is refused."""
import json, os, sys, tempfile, threading, urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

desktop = os.path.join(os.path.dirname(__file__), '..', 'desktop')
sys.path.insert(0, desktop)
tmp = tempfile.mkdtemp()
run = os.path.join(tmp, 'run')
os.makedirs(os.path.join(run, 'aime'), mode=0o700); os.chmod(os.path.join(run, 'aime'), 0o700)  # the daemon makes it 0700; 1.2.0 refuses anything looser
token = 'ab' * 32
open(os.path.join(run, 'aime', 'api-token'), 'w').write(token + '\n')
os.environ['XDG_RUNTIME_DIR'] = run
os.environ['AIME_CONFIG_DIR'] = os.path.join(tmp, 'cfg')
os.environ['XDG_DATA_HOME'] = os.path.join(tmp, 'data')
voice_home = os.path.join(tmp, 'voice-home')
moved = os.path.join(tmp, 'drive', 'voices')
os.makedirs(moved)
open(os.path.join(moved, 'en_US-lessac-medium.onnx'), 'w').write('x')
os.makedirs(os.path.join(os.environ['AIME_CONFIG_DIR']))
open(os.path.join(os.environ['AIME_CONFIG_DIR'], 'config.json'), 'w').write(json.dumps({'localAi': {'storage': os.path.join(tmp, 'drive')}}))

seen = {}

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        seen['authorization'] = self.headers.get('authorization')
        if seen['authorization'] != 'Bearer ' + token:
            self.send_response(401)
            self.end_headers()
            self.wfile.write(b'{"error":"unauthorized"}')
            return
        self.send_response(200)
        self.send_header('content-type', 'text/event-stream')
        self.end_headers()
        self.wfile.write(b'data: {"choices":[{"delta":{"content":"ok"}}]}\n\ndata: [DONE]\n\n')
    def log_message(self, *_a):
        return

httpd = HTTPServer(('127.0.0.1', 0), Handler)
os.environ['AIME_URL'] = 'http://127.0.0.1:%d' % httpd.server_address[1]
os.environ['AIME_VOICE_DIR'] = voice_home
threading.Thread(target=httpd.serve_forever, daemon=True).start()

from aime_gui import ChatStream, api_headers
from jarvis.voice.worker import _voices

fails = 0
def ok(c, m):
    global fails
    print(('ok   ' if c else 'FAIL ') + m)
    fails += 0 if c else 1

req = urllib.request.Request(os.environ['AIME_URL'] + '/v1/chat/completions', data=b'{}', headers=api_headers())
ok(req.get_header('Authorization') == 'Bearer ' + token, 'the chat request carries the session token')
bare = urllib.request.Request(os.environ['AIME_URL'] + '/v1/chat/completions', data=b'{}', headers={'content-type': 'application/json'})
try:
    urllib.request.urlopen(bare, timeout=3)
    ok(False, 'a chat request without the token is refused')
except urllib.error.HTTPError as e:
    ok(e.code == 401, 'a chat request without the token is refused')

text = []
stream = ChatStream('aime-agent/scratch', 'hello')
stream.delta.connect(text.append)
stream.run()
ok(seen.get('authorization') == 'Bearer ' + token and text == ['ok'], 'ChatStream sends the token and reads the reply')
ok(_voices() == moved, 'Piper voices in the chosen storage folder are used')
os.unlink(os.path.join(moved, 'en_US-lessac-medium.onnx'))
ok(_voices() == os.path.join(voice_home, 'voices'), 'without an .onnx file the app data voices folder is used')
httpd.shutdown()
sys.exit(1 if fails else 0)
