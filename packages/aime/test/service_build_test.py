"""Backend build id: replace a stale server, keep a matching one."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'desktop'))
from service_build import (inodes_for_port, needs_restart, pid_is_backend, remote_build, ensure_matching_backend,
                           is_host_backend, foreign_port_message, StatusFailure, other_flatpak_instances,
                           flatpak_kill_argv, host_backend_pids, stop_other_instances, _argv_allowed)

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

stale = []
def deny():
    raise StatusFailure(401, 'unauthorized')
def note_stop():
    stale.append('stop')
def note_start():
    stale.append('start')
got401 = ensure_matching_backend('95886ad', deny, note_stop, note_start, sleep=lambda _s: None)
ok(got401 == 'restarted' and stale == ['stop', 'start'], 'a listener that returns 401 is replaced (%s %s)' % (got401, stale))
refused = []
def down():
    raise OSError(111, 'Connection refused')
got_down = ensure_matching_backend('95886ad', down, lambda: refused.append('stop'), lambda: refused.append('start'), sleep=lambda _s: None, listening=lambda: False)
ok(got_down == 'started' and refused == ['start'], 'connection refused starts a server and does not kill anything')

ps = 'instance application\n111 io.github.venuspcs.AIME\n222 org.mozilla.Firefox\n333 io.github.venuspcs.AIME\n'
ok(other_flatpak_instances(ps, ours='111') == ['333'], 'only the other AIME instance is selected')
ok(flatpak_kill_argv('333') == ['flatpak', 'kill', '333'], 'one instance id is a flatpak kill')
ok(flatpak_kill_argv('io.github.venuspcs.AIME') is None, 'killing every instance by app id is refused')
ok(flatpak_kill_argv('333;rm') is None, 'a shell command is not an instance id')
host = 'pid args\n10 node /app/lib/aime/src/server.mjs\n11 firefox\n12 python3 /app/lib/aime/desktop/aime_gui.py\n13 node /usr/bin/not-ours\n'
ok(host_backend_pids(host, our_pid=12) == [10], 'only the AIME server pid is stopped')
ran = []
stop_other_instances(ps, host, ours='111', our_pid=12, run=lambda argv: ran.append(argv))
ok(ran == [['flatpak', 'kill', '333'], ['kill', '-TERM', '10']], 'the stop list is the other instance and the AIME server')
ok(_argv_allowed(['flatpak', 'kill', '333']) and not _argv_allowed(['flatpak', 'kill', 'io.github.venuspcs.AIME']), 'the host runner rejects killing the whole app id')
ok(not _argv_allowed(['kill', '-TERM', '1']), 'pid 1 is never signaled')

print('PASS service_build' if not fails else 'FAIL service_build')
sys.exit(1 if fails else 0)
