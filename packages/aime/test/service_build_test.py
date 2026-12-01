"""Backend build id: replace a stale server, keep a matching one."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'desktop'))
from service_build import inodes_for_port, needs_restart, pid_is_backend, remote_build, ensure_matching_backend, is_host_backend, foreign_port_message

fails = 0

def ok(c, m):
    global fails
    print(('ok   ' if c else 'FAIL ') + m)
    fails += 0 if c else 1

ok(needs_restart('abc', '') is True, 'a server with no build id is stale')
ok(needs_restart('abc', 'old') is True, 'a different build id is stale')
ok(needs_restart('abc', 'abc') is False, 'the same build id is kept')
ok(needs_restart('', 'abc') is False, 'without a local id nothing is stopped')
ok(remote_build({'self': {'build': 'abc'}}) == 'abc', 'the status endpoint build field is read')
text = 'sl local_address rem_address st tx rx tr tm->when retrnsmt uid timeout inode\n0: 0100007F:223D 00000000:0000 0A 0:0 0:0 0 0 0 12345 1 0 0 0 100\n'
ok(inodes_for_port(text, 8765) == ['12345'], 'port 8765 maps to its socket inode')
ok(pid_is_backend('node /app/lib/aime/src/server.mjs') and not pid_is_backend('python3 aime_gui.py'), 'only the backend process is stopped')
ok(is_host_backend('node /home/user/.local/opt/aime/src/server.mjs') and not is_host_backend('node /app/lib/aime/src/server.mjs'), 'the host copy is not the Flatpak')
ok('systemctl --user stop aime.service' in foreign_port_message('node /home/user/.local/opt/aime/src/server.mjs'), 'a foreign listener gets the exact commands')
ok(foreign_port_message('node /app/lib/aime/src/server.mjs') == '', 'the Flatpak server is not a foreign listener')

calls = []
def fetch():
    calls.append('fetch')
    if not calls.count('fetch') > 1 and not hasattr(fetch, 'done'):
        fetch.done = True
        return {'self': {'build': 'old'}}
    return {'self': {'build': 'new'}}
def stop():
    calls.append('stop')
def start():
    calls.append('start')
got = ensure_matching_backend('new', fetch, stop, start, sleep=lambda _s: None)
ok(got == 'restarted' and calls == ['fetch', 'stop', 'start'], f'stale backend is stopped and the new one started ({calls}, {got})')
ok(ensure_matching_backend('new', lambda: {'self': {'build': 'new'}}, stop, start, sleep=lambda _s: None) == 'kept', 'a matching backend is left running')
ok(ensure_matching_backend('new', lambda: {'self': {'build': 'old', 'busy': 2}}, stop, start, sleep=lambda _s: None) == 'waiting', 'a running job is not stopped to swap builds')

print('PASS service_build' if not fails else 'FAIL service_build')
sys.exit(1 if fails else 0)
