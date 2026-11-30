#!/usr/bin/python3
"""One password, then a cookie. Open WebUI's Bearer token is left alone."""
import importlib.util
import os
import socket
import tempfile
import threading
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
ok(gate.read_session(token, key, now=1_700_000_000) == 'alice', 'a fresh cookie is the account that signed in')
ok(gate.read_session(token, key, now=1_700_000_000 + gate.MAX_AGE + 1) == '', 'an expired cookie is refused')
ok(gate.read_session(token[:-2] + '00', key, now=1_700_000_000) == '', 'a changed cookie is refused')
ok(gate.safe_next('https://evil.example') == '/', 'an off-site next page is dropped')

conf = (here / 'cyberdeck-nomad-gate.conf').read_text() + (here / 'cyberdeck-nomad-gate-auth-locations.conf').read_text()
code = '\n'.join(line for line in conf.splitlines() if not line.strip().startswith('#'))
ok('auth_pam' not in code and 'WWW-Authenticate' not in code, 'the gate does not use the browser Basic dialog')
ok(conf.count('auth_request /cyberdeck-check') == 2, 'both ports check the cookie')
ok('X-Cyberdeck-Email' in conf and 'X-Cyberdeck-Name' in conf, 'Open WebUI receives the trusted headers')
ok('proxy_set_header Authorization $http_authorization' in conf, 'Open WebUI still receives its Bearer token')
ok('location ~' not in conf, 'api and websocket paths are not exempt from the cookie')
script = (here / 'cyberdeck-nomad-gate').read_text()
ok('gpasswd -d www-data shadow' in script, 'a re-run takes www-data back out of shadow')
ok('gpasswd -a' not in script and 'usermod' not in script, 'the gate does not put www-data in shadow')
fw = (here / '../installer/cyberdeck-lan-firewall').read_text()
ok('uid-owner www-data' in fw and 'dport 3000' in fw and '-j REJECT' in fw, 'port 3000 stays closed except for root and the gate')

os.environ['CYBERDECK_GATE_FAKE'] = 'alice:secret'
gate.authenticate = lambda user, password, rhost='': user == 'alice' and password == 'secret'

tmpdir = tempfile.TemporaryDirectory()
sock = os.path.join(tmpdir.name, 'auth.sock')
log = os.path.join(tmpdir.name, 'gate.log')
gate.LOG_PATH = log
server = gate.Server(sock, key)
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()

def talk(method, path, headers=None, body=b''):
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.connect(sock)
    head = ''.join(f'{k}: {v}\r\n' for k, v in (headers or {}).items())
    client.sendall(f'{method} {path} HTTP/1.0\r\n{head}Content-Length: {len(body)}\r\n\r\n'.encode() + body)
    data = b''
    while True:
        chunk = client.recv(65536)
        if not chunk:
            break
        data += chunk
    client.close()
    text = data.decode('utf-8', 'replace')
    return text.split(' ', 2)[1], text

status, _ = talk('GET', '/check')
ok(status == '401', 'a request with no cookie is not logged in')
status, page = talk('POST', '/cyberdeck-login', {'Content-Type': 'application/x-www-form-urlencoded'}, b'username=alice&password=secret&next=/api/config')
ok(status == '302' and 'HttpOnly' in page and 'Secure' in page and 'Location: /api/config' in page, 'a good password sets an HttpOnly Secure cookie')
token = page.split('cyberdeck_session=', 1)[1].split(';', 1)[0]
status, page = talk('GET', '/check', {'Cookie': 'cyberdeck_session=' + token, 'Authorization': 'Bearer tok123'})
ok(status == '200' and 'X-Cyberdeck-User: alice' in page, 'a later call keeps the account when Authorization is a Bearer token')
server.shutdown()
tmpdir.cleanup()

print('PASS nomad gate' if not fails else 'FAIL nomad gate')
raise SystemExit(1 if fails else 0)
