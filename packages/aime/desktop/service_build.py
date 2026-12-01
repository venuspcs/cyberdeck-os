"""Restart a stale local AIME backend after a Flatpak update.

The new GUI and the new server share one build id. A process left over from the
previous install keeps serving the old code on port 8765 until something stops it.
"""
from __future__ import annotations
import os, signal, time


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


def ensure_matching_backend(local, fetch_status, stop, start, sleep=None):
    """Stop a stale backend and start this install. Returns 'kept', 'started', 'waiting', or 'restarted'.
    A running job is left alone."""
    pause = sleep or time.sleep
    try:
        status = fetch_status()
    except Exception:
        status = None
    if status is not None and not needs_restart(local, remote_build(status)):
        return 'kept'
    if status is not None and backend_busy(status):
        return 'waiting'
    if status is not None:
        stop()
        pause(0.2)
    start()
    return 'restarted' if status is not None else 'started'
