"""A password prompt does not appear unless the user asked for that step."""
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'desktop'))
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from promptgate import (  # noqa: E402
    allow_prompt, append_audit, audit_line, note_root_requests, purpose_for_argv, purpose_for_helper,
)

fails = 0


def ok(cond, message):
    global fails
    print(('ok   ' if cond else 'FAIL ') + message)
    fails += 0 if cond else 1


now = int(time.time() * 1000)
stale = {'id': 'abc', 'job': '1d4f9d81', 'command': 'sudo apt install rg', 'status': 'pending', 'requested': now - 11 * 60 * 1000}
fresh = {'id': 'def', 'job': '1d4f9d81', 'command': 'sudo apt install rg', 'status': 'pending', 'requested': now}
logged = []
pending = note_root_requests([stale, fresh], now, lambda **fields: logged.append(fields))
ok(len(pending) == 1 and pending[0]['id'] == 'def', 'a fresh agent request stays in the queue')
ok(logged and logged[0]['outcome'] == 'expired' and logged[0]['action'] == 'sudo apt install rg', 'a stale agent request expires instead of prompting')
ok(all(item.get('prompt') is not True for item in logged), 'expiry does not ask for a password')

logged.clear()
again = note_root_requests([fresh], now, lambda **fields: logged.append(fields))
ok(len(again) == 1 and logged == [], 'polling a waiting request does not log a prompt and does not ask')
ok(allow_prompt(False, purpose_for_helper('install-ollama')) is False, 'a helper action without a click is refused')
ok(allow_prompt(True, {'feature': 'AIME helper'}) is False, 'a prompt without the command and the reason is refused')
purpose = purpose_for_argv(['/bin/sh', '-c', 'echo helper'])
ok(purpose['feature'] == 'Install the AIME helper' and 'sha256=' in purpose['action'] and '/bin/sh' in purpose['why'], 'the helper installer names /bin/sh and its sha256')

with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, 'audit.log')
    line = append_audit('user', 'AIME helper', '/usr/libexec/aime/aime-priv setup-zram', 'Add compressed swap.', 'denied', path=path)
    text = open(path).read()
    mode = os.stat(path).st_mode & 0o777
    ok('outcome="denied"' in text and 'setup-zram' in text and line in text, 'the audit log records the feature, command, and outcome')
    ok(mode == 0o600, 'the audit log is readable by this user only')

try:
    import PyQt6  # noqa: F401
except ImportError:
    print('SKIP prompt spawn check (PyQt6 not installed)')
    sys.exit(fails)

os.environ['AIME_DATA_DIR'] = tempfile.mkdtemp()
import aime_gui  # noqa: E402

spawned = []
real_run = aime_gui.subprocess.run


def boom(*args, **kwargs):
    spawned.append(args)
    raise AssertionError('a password prompt was started')


aime_gui.subprocess.run = boom
code, out = aime_gui.run_privileged(
    ['/usr/libexec/aime/aime-priv', 'setup-zram'],
    user_action=False,
    purpose=purpose_for_helper('setup-zram'),
)
ok(code == 126 and spawned == [], 'run_privileged does not start pkexec or sudo without a user action')
ok('password' in out.lower() or 'user' in out.lower(), 'the refusal says why no prompt appeared')

confirmed = []


def allow(purpose):
    confirmed.append(purpose)
    return False


aime_gui.confirm_purpose = allow
code, out = aime_gui.run_privileged(
    ['/usr/libexec/aime/aime-priv', 'install-ollama'],
    user_action=True,
    purpose=purpose_for_helper('install-ollama'),
)
ok(code == 126 and spawned == [] and confirmed and confirmed[0]['action'].endswith('install-ollama'), 'a user action still shows the command, and cancel does not start pkexec')
aime_gui.subprocess.run = real_run

print('PASS prompt gate' if fails == 0 else 'FAIL prompt gate')
sys.exit(fails)
