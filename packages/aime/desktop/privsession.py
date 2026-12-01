"""In-memory administrator-password hold for AIME install/update/repair only.

The password is never written to config, never logged, and never sent on the
network. It lives only in this process. A fresh start (crash recovery, reboot,
or a new app launch) therefore begins with nothing stored. A timer or the end
of a job wipes it. The coding agent and chat-driven root dialogs cannot use it.
"""
from __future__ import annotations
import os, time

# Preference values only (never a secret). Used by settings and tests.
MODES = ('1m', '5m', '15m', 'job')
MODE_SECONDS = {'1m': 60, '5m': 300, '15m': 900}

_secret = None          # bytearray or None
_expires_mono = None    # time.monotonic() deadline, or None
_job_only = False
_on_change = None       # optional GUI callback, no secret passed


def _notify():
    cb = _on_change
    if cb:
        try: cb()
        except Exception: pass


def wipe():
    """Forget the password immediately and overwrite the in-memory bytes."""
    global _secret, _expires_mono, _job_only
    if _secret is not None:
        for i in range(len(_secret)):
            _secret[i] = 0
        _secret = None
    _expires_mono = None
    _job_only = False
    _notify()


def on_change(cb):
    global _on_change
    _on_change = cb


def hold(password, mode):
    """Store a password in RAM only. mode is 1m, 5m, 15m, or job."""
    if mode not in MODES:
        raise ValueError('invalid remember duration')
    if not isinstance(password, str) or not password:
        raise ValueError('empty password')
    wipe()
    global _secret, _expires_mono, _job_only
    _secret = bytearray(password.encode('utf-8'))
    if mode == 'job':
        _job_only = True
        _expires_mono = None
    else:
        _job_only = False
        _expires_mono = time.monotonic() + MODE_SECONDS[mode]
    _notify()


def held():
    """True if a password is currently stored and not yet expired."""
    return remaining() is not False


def remaining():
    """Seconds left, True if held until the job ends, or False if nothing is stored."""
    global _secret
    if _secret is None:
        return False
    if _job_only:
        return True
    if _expires_mono is None:
        wipe()
        return False
    left = _expires_mono - time.monotonic()
    if left <= 0:
        wipe()
        return False
    return left


def remaining_label():
    r = remaining()
    if r is False:
        return 'No password is stored.'
    if r is True:
        return 'Stored until this install, update, or repair job finishes.'
    s = int(r + 0.99)
    m, sec = divmod(s, 60)
    if m:
        return f'Stored. Forgets in {m} min {sec} s.'
    return f'Stored. Forgets in {sec} s.'


def wipe_if_job_done():
    """Called when an install/update/repair job completes or fails."""
    if _job_only:
        wipe()


def take_for_helper():
    """Mutable copy of the secret for the allowlisted helper only. Caller must zero it."""
    r = remaining()
    if r is False or _secret is None:
        return None
    return bytearray(_secret)


# Crash-recovery / leftover sweep: we never persist the password, but remove
# any mistakenly dropped files from older experiments so a restart is clean.
_LEFTOVER_NAMES = ('password', 'sudo-password', 'admin-password', 'remembered-password')


def wipe_leftover_files(config_dir):
    """Delete any leftover secret-looking files under the AIME config dir. No-op if absent."""
    if not config_dir:
        return
    try:
        names = os.listdir(config_dir)
    except OSError:
        return
    for n in names:
        if n.lower() in _LEFTOVER_NAMES or n.lower().endswith('.secret'):
            path = os.path.join(config_dir, n)
            try:
                if os.path.isfile(path) and os.path.samefile(os.path.dirname(os.path.abspath(path)), os.path.abspath(config_dir)):
                    os.remove(path)
            except OSError:
                pass


# A new import of this module (a new process) starts with nothing held.
wipe_leftover_files(os.environ.get('AIME_CONFIG_DIR') or os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.join(os.path.expanduser('~'), '.config'), 'aime'))
