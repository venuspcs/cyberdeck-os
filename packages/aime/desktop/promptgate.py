"""Password and polkit prompts.

A prompt is allowed only after a direct user action, and only with a feature,
the exact command or allowlisted action, and a reason. Agent root requests
stay in a queue. They expire. They never open a password dialog by themselves.
"""
from __future__ import annotations

import json
import os
import time

from localtime import format_local

TTL_MS = 10 * 60 * 1000

HELPER_WHY = {
    'helper': 'Copy the AIME helper and its policy onto this computer.',
    'setup-zram': 'Add compressed swap when this computer has no swap.',
    'install-ollama': 'Install the pinned Ollama build for local models.',
    'update-flatpak': 'Update this AIME install.',
    'repair-flatpak': 'Repair this AIME install.',
    'install-prereqs': 'Install the packages AIME is missing.',
    'prepare-storage': 'Create the folder you chose for local models.',
    'container': 'Load a local container image you asked for.',
}


def allow_prompt(user_action, purpose):
    """True only when the user asked and the prompt can name what it will do."""
    if not user_action or not isinstance(purpose, dict):
        return False
    return all(str(purpose.get(key) or '').strip() for key in ('feature', 'action', 'why'))


def purpose_for_helper(verb, action=None):
    return {
        'source': 'user',
        'feature': 'Set up this computer' if verb == 'helper' else 'AIME helper',
        'action': action or ('/usr/libexec/aime/aime-priv ' + verb),
        'why': HELPER_WHY.get(verb, 'Run one allowlisted AIME helper action you asked for.'),
    }


def purpose_for_argv(argv):
    """Describe a command the user already asked to run."""
    argv = [str(a) for a in (argv or [])]
    if len(argv) >= 3 and argv[0] == '/bin/sh' and argv[1] == '-c':
        import hashlib
        digest = hashlib.sha256(argv[2].encode()).hexdigest()
        return {
            'source': 'user',
            'feature': 'Install the AIME helper',
            'action': '/bin/sh -c <installer> sha256=' + digest,
            'why': 'The system dialog may only say /bin/sh. This is the installer it will run, and the sha256 is the script above.',
        }
    if argv and argv[0].endswith('aime-priv'):
        verb = argv[1] if len(argv) > 1 else 'helper'
        return purpose_for_helper(verb, action=' '.join(argv))
    return {
        'source': 'user',
        'feature': 'Approved command',
        'action': ' '.join(argv),
        'why': 'You approved this exact command.',
    }


def purpose_for_request(req):
    job = str((req or {}).get('job') or 'unknown')[:8]
    command = str((req or {}).get('command') or '')
    return {
        'source': 'agent',
        'feature': 'Agent job ' + job,
        'action': command,
        'why': 'The agent filed this command. It stays in the queue until you open it, and it does not run unless you approve it.',
    }


def fresh_requests(items, now_ms):
    pending, expired = [], []
    for req in items or []:
        if not isinstance(req, dict):
            continue
        if req.get('status') not in (None, 'pending'):
            continue
        requested = int(req.get('requested') or now_ms)
        if now_ms - requested >= TTL_MS:
            expired.append(req)
        else:
            pending.append(req)
    return pending, expired


def note_root_requests(items, now_ms, audit):
    """Update the queue. This never asks for a password."""
    pending, expired = fresh_requests(items, now_ms)
    for req in expired:
        purpose = purpose_for_request(req)
        audit(source='agent', feature=purpose['feature'], action=purpose['action'], why='The request expired before you opened the queue.', outcome='expired')
    return pending


def audit_line(source, feature, action, why, outcome, when=None):
    stamp = format_local((when or time.time() * 1000) / 1000)
    fields = {
        'source': source,
        'feature': feature,
        'action': action,
        'why': why,
        'outcome': outcome,
    }
    body = ' '.join('%s=%s' % (key, json.dumps(str(value))) for key, value in fields.items())
    return stamp + ' ' + body


def audit_path():
    base = os.environ.get('AIME_DATA_DIR') or os.path.join(
        os.environ.get('XDG_DATA_HOME') or os.path.join(os.path.expanduser('~'), '.local', 'share'), 'aime')
    return os.path.join(base, 'audit.log')


def append_audit(source, feature, action, why, outcome, when=None, path=None):
    line = audit_line(source, feature, action, why, outcome, when)
    dest = path or audit_path()
    folder = os.path.dirname(dest)
    os.makedirs(folder, mode=0o700, exist_ok=True)
    try:
        os.chmod(folder, 0o700)
    except OSError:
        pass
    fd = os.open(dest, os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o600)
    try:
        os.write(fd, (line + '\n').encode())
    finally:
        os.close(fd)
    try:
        os.chmod(dest, 0o600)
    except OSError:
        pass
    return line
