#!/usr/bin/python3
"""Cookie gate: one PAM login, then Open WebUI's Bearer token is left alone."""
import importlib.util
import os
import socket
import tempfile
import threading
import time
from pathlib import Path

here = Path(__file__).resolve().parent
os.environ['CYBERDECK_GATE_KEY'] = str(here / 'no-such-key')
os.environ['CYBERDECK_GATE_SOCK'] = '/tmp/cyberdeck-gate-test.sock'
os.environ['CYBERDECK_GATE_LOG'] = '/tmp/cyberdeck-gate-test.log'

spec = importlib.util.spec_from_file_location('nomad_gate_auth', here / 'nomad-gate-auth.py')
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)

fails = 0

def ok(cond, msg):
    global fails
    print(('ok   ' if cond else 'FAIL ') + msg)
    if not cond:
        fails += 1

key = b'0123456789abcdef0123456789abcdef'
token = gate.sign_session('alice', key, now=1_700_000_000)
ok(gate.read_session(token, key, now=1_700_000_000) == 'alice', 'a fresh cookie is the user who signed in')
ok(gate.read_session(token, key, now=1_700_000_000 + gate.MAX_AGE + 1) == '', 'an expired cookie is refused')
ok(gate.read_session(token[:-2] + '00', key, now=1_700_000_000) == '', 'a changed cookie is refused')
ok(gate.read_session(gate.sign_session('a.b', key, now=1), key, now=1) == 'a.b', 'a dotted account name survives the cookie')
ok(gate.safe_next('/chat') == '/chat', 'a local path is kept')
ok(gate.safe_next('https://evil.example') == '/', 'an off-site next page is dropped')
ok(gate.safe_next('//evil.example') == '/', 'a scheme-relative next page is dropped')

compose = (here / 'nomad-compose.yml.in').read_text()
off = gate.set_webui_gate(compose, False)
ok('WEBUI_AUTH_TRUSTED_' not in off, 'gate off removes the trusted-header requirement')
ok('ENABLE_SIGNUP=false' not in off and 'WEBUI_AUTH=true' in off, 'gate off leaves the normal login form')
ok('OLLAMA_BASE_URL=__OLLAMA_BASE_URL__' in off, 'gate off leaves the model URL')
on = gate.set_webui_gate(off, True)
ok(on.count('WEBUI_AUTH_TRUSTED_EMAIL_HEADER=X-Cyberdeck-Email') == 1, 'gate on puts the email header on Open WebUI once')
ok(on.count('WEBUI_AUTH_TRUSTED_NAME_HEADER=X-Cyberdeck-Name') == 1, 'gate on puts the name header on Open WebUI once')
ok(gate.set_webui_gate(on, True) == on, 'turning the gate on twice does not duplicate headers')
admin = on.split('  open-webui:', 1)[0]
ok('WEBUI_AUTH_TRUSTED_' not in admin, 'the Nomad admin service does not take the WebUI headers')

conf = (here / 'cyberdeck-nomad-gate.conf').read_text()
code = '\n'.join(line for line in conf.splitlines() if not line.strip().startswith('#'))
ok('auth_pam' not in code and 'auth_basic' not in code, 'the gate does not use Basic or in-worker PAM')
ok(conf.count('auth_request /cyberdeck-check') == 2, 'both ports check the cookie')
ok('X-Cyberdeck-Email' in conf and 'X-Cyberdeck-Name' in conf, 'Open WebUI still receives the trusted headers')
script = (here / 'cyberdeck-nomad-gate').read_text()
ok('gpasswd -d www-data shadow' in script, 'a re-run takes www-data back out of shadow')
ok('gpasswd -a' not in script and 'usermod' not in script, 'the gate does not put www-data in shadow')

real = gate.authenticate('nosuch-cyberdeck-user', 'nope', '127.0.0.1')
ok(real is False, 'a wrong account is refused by PAM')

tmpdir = tempfile.TemporaryDirectory()
sock = os.path.join(tmpdir.name, 'auth.sock')
log = os.path.join(tmpdir.name, 'gate.log')
os.environ['CYBERDECK_GATE_LOG'] = log
gate.LOG_PATH = log
gate.authenticate = lambda user, password, rhost='': user == 'alice' and password == 'secret'
server = gate.Server(sock, key)
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()

def talk(method, path, headers=None, body=b''):
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.connect(sock)
    head = ''.join(f'{k}: {v}\r\n' for k, v in (headers or {}).items())
    req = f'{method} {path} HTTP/1.0\r\n{head}Content-Length: {len(body)}\r\n\r\n'.encode() + body
    client.sendall(req)
    data = b''
    while True:
        chunk = client.recv(65536)
        if not chunk:
            break
        data += chunk
    client.close()
    text = data.decode('utf-8', 'replace')
    status = text.split(' ', 2)[1]
    return status, text

status, _ = talk('GET', '/check')
ok(status == '401', 'a request with no cookie is sent to the login page')
status, page = talk('POST', '/cyberdeck-login', {'Content-Type': 'application/x-www-form-urlencoded'}, b'username=alice&password=secret&next=https://evil.example')
ok(status == '302' and 'Location: /' in page and 'evil.example' not in page, 'a good password sets a cookie and stays on this computer')
token = page.split('cyberdeck_session=', 1)[1].split(';', 1)[0]
status, page = talk('GET', '/check', {'Cookie': 'cyberdeck_session=' + token})
ok(status == '200' and 'X-Cyberdeck-User: alice' in page, 'later requests keep the same user without the password')
status, _ = talk('POST', '/cyberdeck-login', {'Content-Type': 'application/x-www-form-urlencoded', 'X-Cyberdeck-Client': '203.0.113.8'}, b'username=bob&password=nope&next=/')
ok(status == '401', 'a wrong password is refused')
logged = Path(log).read_text()
ok("PAM: user 'bob' - not authenticated: Authentication failure, client: 203.0.113.8" in logged, 'a failure is logged for fail2ban')
server.shutdown()
tmpdir.cleanup()

print('PASS nomad gate' if not fails else 'FAIL nomad gate')
raise SystemExit(1 if fails else 0)
