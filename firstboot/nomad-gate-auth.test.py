#!/usr/bin/python3
"""The gate still asks for the Cyberdeck password. The check runs as root."""
import base64
import importlib.util
import os
import socket
import tempfile
import threading
from pathlib import Path

here = Path(__file__).resolve().parent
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

def basic(user, password):
    token = base64.b64encode(f'{user}:{password}'.encode()).decode()
    return 'Basic ' + token

ok(gate.basic_credentials(basic('alice', 'secret')) == ('alice', 'secret'), 'a Basic header is the account and password')
ok(gate.basic_credentials(basic('a.b', 'x')) == ('a.b', 'x'), 'a dotted account name is kept')
ok(gate.basic_credentials('') == ('', ''), 'a missing header is not a login')
ok(gate.basic_credentials('Bearer abc') == ('', ''), 'a Bearer token is not treated as the gate password')

compose = (here / 'nomad-compose.yml.in').read_text()
off = gate.set_webui_gate(compose, False)
ok('WEBUI_AUTH_TRUSTED_' not in off, 'gate off removes the trusted-header requirement')
ok('ENABLE_SIGNUP=false' not in off and 'WEBUI_AUTH=true' in off, 'gate off leaves the normal login form')
on = gate.set_webui_gate(off, True)
ok(on.count('WEBUI_AUTH_TRUSTED_EMAIL_HEADER=X-Cyberdeck-Email') == 1, 'gate on puts the email header on Open WebUI once')
ok(on.count('WEBUI_AUTH_TRUSTED_NAME_HEADER=X-Cyberdeck-Name') == 1, 'gate on puts the name header on Open WebUI once')
admin = on.split('  open-webui:', 1)[0]
ok('WEBUI_AUTH_TRUSTED_' not in admin, 'the Nomad admin service does not take the WebUI headers')

conf = (here / 'cyberdeck-nomad-gate.conf').read_text()
code = '\n'.join(line for line in conf.splitlines() if not line.strip().startswith('#'))
ok('auth_pam' not in code, 'the nginx worker does not call PAM itself')
ok('cyberdeck-login' not in conf, 'there is no separate login page')
ok(conf.count('auth_request /cyberdeck-check') == 2, 'both ports ask the root helper')
ok(conf.count('WWW-Authenticate') == 2, 'a failed check is the browser password dialog')
ok('proxy_set_header Authorization $http_authorization' in conf, 'the helper sees the Basic header')
ok('X-Cyberdeck-Email' in conf and 'X-Cyberdeck-Name' in conf, 'Open WebUI receives the trusted headers')
script = (here / 'cyberdeck-nomad-gate').read_text()
ok('gpasswd -d www-data shadow' in script, 'a re-run takes www-data back out of shadow')
ok('gpasswd -a' not in script and 'usermod' not in script, 'the gate does not put www-data in shadow')
fw = (here / '../installer/cyberdeck-lan-firewall').read_text()
ok('uid-owner www-data' in fw and 'dport 3000' in fw and '-j REJECT' in fw, 'port 3000 stays closed except for root and the gate')

real = gate.authenticate('nosuch-cyberdeck-user', 'nope', '127.0.0.1')
ok(real is False, 'a wrong account is refused by PAM')

tmpdir = tempfile.TemporaryDirectory()
sock = os.path.join(tmpdir.name, 'auth.sock')
log = os.path.join(tmpdir.name, 'gate.log')
gate.LOG_PATH = log
gate.authenticate = lambda user, password, rhost='': user == 'alice' and password == 'secret'
server = gate.Server(sock)
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()

def talk(headers=None):
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.connect(sock)
    head = ''.join(f'{k}: {v}\r\n' for k, v in (headers or {}).items())
    client.sendall(f'GET /check HTTP/1.0\r\n{head}\r\n'.encode())
    data = b''
    while True:
        chunk = client.recv(65536)
        if not chunk:
            break
        data += chunk
    client.close()
    text = data.decode('utf-8', 'replace')
    return text.split(' ', 2)[1], text

status, _ = talk()
ok(status == '401', 'a request with no password is the browser dialog')
status, page = talk({'Authorization': basic('alice', 'secret')})
ok(status == '200' and 'X-Cyberdeck-User: alice' in page, 'a good password names the account for the trusted headers')
status, _ = talk({'Authorization': basic('bob', 'nope'), 'X-Cyberdeck-Client': '203.0.113.8'})
ok(status == '401', 'a wrong password is refused')
logged = Path(log).read_text()
ok("PAM: user 'bob' - not authenticated: Authentication failure, client: 203.0.113.8" in logged, 'a failure is logged for fail2ban')
server.shutdown()
tmpdir.cleanup()

print('PASS nomad gate' if not fails else 'FAIL nomad gate')
raise SystemExit(1 if fails else 0)
