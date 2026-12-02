"""In-memory remember-password session: never written to disk, expiry, job-done wipe."""
import os, sys, tempfile, time
root = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, os.path.join(root, 'desktop'))
td = tempfile.mkdtemp()
os.environ['AIME_CONFIG_DIR'] = td
# leftover file must be wiped on import
open(os.path.join(td, 'password'), 'w').write('should-not-survive')
import importlib
import privsession
importlib.reload(privsession)
fails = 0

def ok(c, m):
    global fails
    print(('ok   ' if c else 'FAIL ') + m)
    fails += 0 if c else 1

ok(not os.path.exists(os.path.join(td, 'password')), 'leftover password file is removed on import')
ok(privsession.held() is False, 'a new process starts with nothing held')
ok(privsession.remaining_label() == 'No password is stored.', 'empty label')

try:
    privsession.hold('secret', 'nope')
    ok(False, 'invalid duration must raise')
except ValueError:
    ok(True, 'invalid duration raises')

privsession.hold('hunter2', '1m')
ok(privsession.held() is True, '1m hold')
copy = privsession.take_for_helper()
ok(copy == b'hunter2', 'take_for_helper returns a copy')
copy = b''
# still held until timer/job/forget
ok(privsession.held() is True, 'take does not wipe a timed hold')
lab = privsession.remaining_label()
ok(lab.startswith('Stored. Forgets in'), f'timer label: {lab}')

# Must not appear in the config dir
for dirpath, _, names in os.walk(td):
    for n in names:
        body = open(os.path.join(dirpath, n), 'rb').read() if os.path.isfile(os.path.join(dirpath, n)) else b''
        ok(b'hunter2' not in body, f'secret not written to {n}')

privsession.wipe()
ok(privsession.held() is False, 'Forget wipes immediately')
ok(privsession.take_for_helper() is None, 'take after wipe is empty')

privsession.hold('abc', 'job')
ok(privsession.remaining_label().startswith('Stored until'), 'job-mode label')
privsession.wipe_if_job_done()
ok(privsession.held() is False, 'job-done wipes in job mode')

privsession.hold('xyz', '5m')
privsession.wipe_if_job_done()
ok(privsession.held() is True, 'job-done does not wipe a timed hold')
privsession.wipe()

# 1-second expiry via monkeypatch of MODE_SECONDS is not public; call hold and rewind clock.
privsession.hold('short', '1m')
privsession._expires_mono = time.monotonic() - 1
ok(privsession.held() is False, 'expired timer wipes on held()')
ok(privsession.take_for_helper() is None, 'expired take is empty')

# never log the secret through remaining_label
privsession.hold('very-secret-value', '15m')
ok('very-secret-value' not in privsession.remaining_label(), 'label does not include the password')
privsession.wipe()

print('PASS privsession' if not fails else 'FAIL privsession')
sys.exit(1 if fails else 0)
