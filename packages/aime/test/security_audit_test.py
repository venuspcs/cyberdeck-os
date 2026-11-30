"""PoCs for the pre-release findings. Each one is the old attack, and it must fail."""
import os
import stat
import sys
import tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'desktop'))
import privsession
from trustexe import clear_sudo_timestamp_argv, remembered_sudo_argv, resolve_root_argv, trusted_executable, zero_buffer

fails = 0

def ok(cond, msg):
    global fails
    print(('ok   ' if cond else 'FAIL ') + msg)
    fails += 0 if cond else 1

# C1: a user-writable apt earlier on PATH must not become the root command.
tmp = tempfile.mkdtemp()
fake = os.path.join(tmp, 'apt')
with open(fake, 'w') as fh:
    fh.write('#!/bin/sh\necho pwned\n')
os.chmod(fake, 0o755)
ok(trusted_executable(fake) is None, 'C1 user-writable apt is not a system binary')
ok(resolve_root_argv(['apt', 'update'], lambda _name: fake) is None, 'C1 PATH apt is not what pkexec runs')
real_true = '/usr/bin/true' if os.path.exists('/usr/bin/true') else '/bin/true'
if os.path.exists(real_true):
    got = resolve_root_argv(['true'], lambda _name: real_true)
    ok(got == [real_true], 'C1 a root-owned system binary is still allowed')

# H4: remembered password is not handed to a sudo found on PATH.
argv = remembered_sudo_argv(['/usr/libexec/aime/aime-priv', 'install-ollama'])
ok(argv[0] == '/usr/bin/sudo', 'H4 sudo is /usr/bin/sudo')
ok(argv[1:5] == ['-S', '-p', '', '-k'], 'H4 sudo reads stdin and ignores a cached ticket')
try:
    remembered_sudo_argv(['/tmp/sudo', 'install-ollama'])
    ok(False, 'H4 a fake helper path is refused')
except ValueError:
    ok(True, 'H4 a fake helper path is refused')
ok(clear_sudo_timestamp_argv() == ['/usr/bin/sudo', '-K'], 'M1 the timestamp is removed afterwards')

# M2: the copy handed to sudo can be overwritten. The stored secret is a separate buffer.
privsession.wipe()
privsession.hold('hunter2-secret', '1m')
copy = privsession.take_for_helper()
ok(isinstance(copy, bytearray) and bytes(copy) == b'hunter2-secret', 'M2 take returns a mutable copy')
zero_buffer(copy)
ok(bytes(copy) == b'\x00' * len(b'hunter2-secret'), 'M2 the copy is overwritten')
ok(privsession.take_for_helper() == bytearray(b'hunter2-secret'), 'M2 wiping the copy does not require keeping it')
privsession.wipe()
ok(privsession.take_for_helper() is None, 'M2 wipe clears the stored secret')

print('PASS security audit pocs' if not fails else 'FAIL security audit pocs')
sys.exit(1 if fails else 0)
