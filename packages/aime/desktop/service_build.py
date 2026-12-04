"""Restart a stale local AIME backend after a Flatpak update.

The new GUI and the new server share one build id. A process left over from the
previous install keeps serving the old code on port 8765 until something stops it.
A 401 or 403 from that process means this install's token does not match it.
"""
from __future__ import annotations
import os, re, signal, time

APP_ID = 'io.github.venuspcs.AIME'
_INSTANCE_RE = re.compile(r'^[A-Za-z0-9._-]{1,80}$')


def local_build():
    env = (os.environ.get('AIME_BUILD') or '').strip()
    if env:
        return env
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'BUILD')
    try:
        return open(here).read().strip()
    except OSError:
        return ''


def remote_build(status):
    if not isinstance(status, dict):
        return ''
    self_info = status.get('self') if isinstance(status.get('self'), dict) else {}
    return str(self_info.get('build') or status.get('build') or '').strip()


def needs_restart(local, remote):
    """True when this install has an id and the running server is a different one, or an older one with no id."""
    local = (local or '').strip()
    if not local:
        return False
    return local != (remote or '').strip()


class StatusFailure(Exception):
    """The listener answered, but not with a usable status. code is the HTTP status."""

    def __init__(self, code, body=''):
        super().__init__('status %s' % code)
        self.code = int(code) if code else 0
        self.body = body


def refused(exc):
    """True when nothing accepted the connection. A 401 is an answer, not a refusal."""
    code = getattr(exc, 'code', None)
    if code in (401, 403):
        return False
    if isinstance(exc, StatusFailure):
        return False
    text = str(exc).lower()
    return 'refused' in text or 'errno 111' in text or getattr(exc, 'errno', None) in (111,)


def mismatch_answer(local, status=None, exc=None, listening=False):
    """401, 403, or a body this install cannot read, from something already listening."""
    if isinstance(exc, StatusFailure) and exc.code in (401, 403):
        return True
    code = getattr(exc, 'code', None)
    if code in (401, 403):
        return True
    if exc is not None and not refused(exc) and listening:
        return True
    if listening and status is None and exc is not None:
        return True
    if isinstance(status, dict):
        return needs_restart(local, remote_build(status))
    if listening and status is not None and not isinstance(status, dict):
        return True
    return False


def inodes_for_port(tcp_text, port):
    """Socket inodes listening on port, from /proc/net/tcp or tcp6 text."""
    want = f'{int(port):04X}'
    found = []
    for line in (tcp_text or '').splitlines():
        parts = line.split()
        if len(parts) < 10 or parts[0] == 'sl':
            continue
        _addr, _sep, hexport = parts[1].rpartition(':')
        if hexport.upper() == want:
            found.append(parts[9])
    return found


def pid_is_backend(cmdline):
    text = cmdline or ''
    return 'server.mjs' in text or text.endswith(' aime') or '/aime' in text and 'server' in text


def is_host_backend(cmdline):
    """The old copy under ~/.local/opt/aime, not this Flatpak."""
    text = cmdline or ''
    if '/app/lib/aime/' in text:
        return False
    return '.local/opt/aime' in text or ('server.mjs' in text and 'aime' in text)


PORT_COMMANDS = """systemctl --user stop aime.service
systemctl --user disable aime.service
mkdir -p ~/.config/systemd/user
cp ~/.local/share/flatpak/app/io.github.venuspcs.AIME/current/active/files/share/aime/aime-flatpak.service ~/.config/systemd/user/aime-flatpak.service
systemctl --user daemon-reload
systemctl --user enable --now aime-flatpak.service"""


def foreign_port_message(cmdline):
    if not is_host_backend(cmdline):
        return ''
    return (
        'Another AIME is already using port 8765 (the copy in ~/.local/opt/aime). '
        'This Flatpak will not take the port and will not delete that copy. '
        'After you review, run these commands:\n' + PORT_COMMANDS
    )


def listener_cmdlines(port, *, proc_root='/proc', cmdline_of=None):
    """Command lines of AIME backends listening on port."""
    inodes = set()
    for name in ('tcp', 'tcp6'):
        try:
            text = open(os.path.join(proc_root, 'net', name)).read()
        except OSError:
            continue
        inodes.update(inodes_for_port(text, port))
    if not inodes:
        return []
    found = []
    try:
        entries = os.listdir(proc_root)
    except OSError:
        entries = []
    for pid in entries:
        if not pid.isdigit():
            continue
        fd_dir = os.path.join(proc_root, pid, 'fd')
        try:
            fds = os.listdir(fd_dir)
        except OSError:
            continue
        hit = False
        for fd in fds:
            try:
                target = os.readlink(os.path.join(fd_dir, fd))
            except OSError:
                continue
            if target.startswith('socket:[') and target[8:-1] in inodes:
                hit = True
                break
        if not hit:
            continue
        cmd = cmdline_of(proc_root, pid) if cmdline_of else _cmdline(proc_root, pid)
        if pid_is_backend(cmd):
            found.append(cmd)
    return found


def host_port_conflict(port, *, proc_root='/proc', cmdline_of=None):
    for cmd in listener_cmdlines(port, proc_root=proc_root, cmdline_of=cmdline_of):
        note = foreign_port_message(cmd)
        if note:
            return note
    return ''


def write_port_warning(text, path=None):
    if not text:
        return ''
    dest = path or os.path.join(os.environ.get('XDG_STATE_HOME') or os.path.expanduser('~/.local/state'), 'aime-port-foreign.txt')
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, 'w', encoding='utf-8') as fh:
        fh.write(text.strip() + '\n')
    return dest


def stop_listeners(port, *, proc_root='/proc', cmdline_of=None, kill=None, wait=None, skip_host=False):
    """SIGTERM, then SIGKILL, for AIME backends listening on port. Returns the pids signaled."""
    inodes = set()
    for name in ('tcp', 'tcp6'):
        try:
            text = open(os.path.join(proc_root, 'net', name)).read()
        except OSError:
            continue
        inodes.update(inodes_for_port(text, port))
    if not inodes:
        return []
    pids = []
    try:
        entries = os.listdir(proc_root)
    except OSError:
        entries = []
    for pid in entries:
        if not pid.isdigit():
            continue
        fd_dir = os.path.join(proc_root, pid, 'fd')
        try:
            fds = os.listdir(fd_dir)
        except OSError:
            continue
        hit = False
        for fd in fds:
            try:
                target = os.readlink(os.path.join(fd_dir, fd))
            except OSError:
                continue
            if target.startswith('socket:[') and target[8:-1] in inodes:
                hit = True
                break
        if not hit:
            continue
        cmd = cmdline_of(pid) if cmdline_of else _cmdline(proc_root, pid)
        if pid_is_backend(cmd):
            if skip_host and is_host_backend(cmd):
                continue
            pids.append(int(pid))
    killer = kill or _kill
    pause = wait or time.sleep
    for pid in pids:
        killer(pid, signal.SIGTERM)
    if pids:
        pause(0.4)
        for pid in pids:
            if _alive(proc_root, pid):
                killer(pid, signal.SIGKILL)
    return pids


def _cmdline(proc_root, pid):
    try:
        raw = open(os.path.join(proc_root, pid, 'cmdline'), 'rb').read()
    except OSError:
        return ''
    return raw.replace(b'\0', b' ').decode('utf-8', 'replace')


def _alive(proc_root, pid):
    return os.path.isdir(os.path.join(proc_root, str(pid)))


def _kill(pid, sig):
    try:
        os.kill(pid, sig)
    except OSError:
        pass


def backend_busy(status):
    self_info = (status or {}).get('self') if isinstance(status, dict) else {}
    try:
        return int((self_info or {}).get('busy') or 0) > 0
    except (TypeError, ValueError):
        return False


def our_instance_id(info_text=None):
    if info_text is None:
        try:
            info_text = open('/.flatpak-info', encoding='utf-8').read()
        except OSError:
            info_text = ''
    for line in str(info_text or '').splitlines():
        if line.startswith('instance-id='):
            return line.split('=', 1)[1].strip()
    return (os.environ.get('FLATPAK_INSTANCE_ID') or '').strip()


def other_flatpak_instances(ps_text, app_id=APP_ID, ours=''):
    """Instance ids of this app from `flatpak ps --columns=instance,application`. Not ours."""
    found = []
    for line in str(ps_text or '').splitlines():
        parts = line.split()
        if len(parts) < 2 or parts[0].lower() == 'instance':
            continue
        inst, app = parts[0], parts[1]
        if app != app_id or (ours and inst == ours):
            continue
        if _INSTANCE_RE.match(inst):
            found.append(inst)
    return found


def flatpak_kill_argv(instance, app_id=APP_ID):
    """Argv that kills one AIME instance. None for anything else, including the app id itself."""
    if instance == app_id or not _INSTANCE_RE.match(str(instance or '')):
        return None
    if instance.lower() in ('all', 'help', '--all'):
        return None
    return ['flatpak', 'kill', instance]


def host_backend_pids(ps_text, our_pid=None):
    """Host PIDs whose command line is an AIME server. Never the GUI, never another program."""
    pids = []
    for line in str(ps_text or '').splitlines():
        line = line.strip()
        if not line or line.lower().startswith('pid'):
            continue
        pid, _, cmd = line.partition(' ')
        if not pid.isdigit():
            continue
        if our_pid is not None and int(pid) == int(our_pid):
            continue
        if 'aime_gui.py' in cmd or 'python' in cmd.split()[:1]:
            continue
        if pid_is_backend(cmd) and 'aime' in cmd.lower():
            pids.append(int(pid))
    return pids


def host_kill_argv(pid):
    if isinstance(pid, int) and pid > 1:
        return ['kill', '-TERM', str(pid)]
    return None


def stop_other_instances(ps_text, host_ps_text, *, ours='', our_pid=None, run=None):
    """Stop other AIME flatpak instances and host server processes. run(argv) executes one argv."""
    instances = other_flatpak_instances(ps_text, ours=ours)
    pids = host_backend_pids(host_ps_text, our_pid=our_pid)
    if run is None:
        return {'instances': instances, 'pids': pids}
    for inst in instances:
        argv = flatpak_kill_argv(inst)
        if argv:
            run(argv)
    for pid in pids:
        argv = host_kill_argv(pid)
        if argv:
            run(argv)
    return {'instances': instances, 'pids': pids}


def port_open(port, connect=None):
    if connect is not None:
        return bool(connect(port))
    import socket
    sock = socket.socket()
    sock.settimeout(0.3)
    try:
        sock.connect(('127.0.0.1', int(port)))
        return True
    except OSError:
        return False
    finally:
        sock.close()


def ensure_matching_backend(local, fetch_status, stop, start, sleep=None, listening=None):
    """Stop a stale backend and start this install. Returns 'kept', 'started', 'waiting', or 'restarted'.

    A 401 or 403, or any unreadable answer from an open port, is a mismatched backend.
    A running job on a backend this install can read is left alone. Connection refused just starts.
    """
    pause = sleep or time.sleep
    status = None
    exc = None
    try:
        status = fetch_status()
    except Exception as err:
        exc = err
    is_listening = False
    if isinstance(exc, StatusFailure) or getattr(exc, 'code', None) in (401, 403):
        is_listening = True
    elif exc is not None and not refused(exc):
        is_listening = True if listening is None else bool(listening())
    elif exc is None and status is not None:
        is_listening = True
    if not mismatch_answer(local, status, exc, is_listening):
        if isinstance(status, dict) and not needs_restart(local, remote_build(status)):
            return 'kept'
        start()
        return 'started'
    if isinstance(status, dict) and backend_busy(status):
        return 'waiting'
    stop()
    pause(0.2)
    start()
    return 'restarted'


def _argv_allowed(argv):
    if list(argv[:2]) == ['flatpak', 'ps']:
        return True
    if list(argv[:2]) == ['ps', '-eo'] and len(argv) == 3 and argv[2] == 'pid,args':
        return True
    if len(argv) == 3 and argv[0] == 'flatpak' and argv[1] == 'kill' and flatpak_kill_argv(argv[2]):
        return True
    if len(argv) == 3 and argv[0] == 'kill' and argv[1] == '-TERM' and str(argv[2]).isdigit() and int(argv[2]) > 1:
        return True
    return False


def run_host(argv, timeout=8):
    """Run one allowlisted host command. Inside Flatpak it goes through flatpak-spawn --host."""
    if not _argv_allowed(argv):
        raise ValueError('refusing a command that is not an AIME stop')
    import subprocess
    cmd = list(argv)
    if os.path.exists('/.flatpak-info'):
        cmd = ['flatpak-spawn', '--host', *cmd]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return proc.stdout or ''


def stop_stale_on_port(port, run=None):
    """Stop an AIME server on this port. Never a host install in ~/.local/opt/aime, never another program."""
    signaled = stop_listeners(int(port), skip_host=True)
    caller = run or run_host
    try:
        ps = caller(['flatpak', 'ps', '--columns=instance,application'])
    except Exception:
        ps = ''
    try:
        host = caller(['ps', '-eo', 'pid,args'])
    except Exception:
        host = ''
    stopped = stop_other_instances(ps, host, ours=our_instance_id(), our_pid=os.getpid(), run=caller if run else caller)
    stopped['signaled'] = signaled
    return stopped


def wait_until_ready(fetch_status, local, tries=20, sleep=None):
    """True when this install's build id answers. A 401 is not ready."""
    pause = sleep or time.sleep
    for _ in range(tries):
        try:
            status = fetch_status()
        except Exception:
            status = None
        if isinstance(status, dict) and not needs_restart(local, remote_build(status)):
            return True
        pause(0.25)
    return False
