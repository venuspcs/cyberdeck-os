"""Resolve programs AIME may run as root.

A name is never taken from PATH. Only a root-owned executable whose real path
sits in a system directory is accepted, so a writable copy earlier on PATH
cannot be the program the password dialog runs.
"""
from __future__ import annotations
import os
import re
import stat

SYSTEM_DIRS = ('/bin', '/sbin', '/usr/bin', '/usr/sbin')
HELPER = '/usr/libexec/aime/aime-priv'


def trusted_executable(path):
    """Absolute real path, or None when the file is not a system root binary."""
    if not path or not os.path.isabs(path):
        return None
    try:
        real = os.path.realpath(path)
        st = os.stat(real)
    except OSError:
        return None
    if not stat.S_ISREG(st.st_mode):
        return None
    if st.st_uid != 0:
        return None
    if st.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
        return None
    parent = os.path.dirname(real)
    if real == HELPER or parent in SYSTEM_DIRS:
        return real
    return None


# Programs that run whatever their arguments or a file tell them to. The dialog can show
# "sh fix.sh" truthfully and the file can still change before the password is typed.
RUNNERS = frozenset((
    'sh', 'bash', 'dash', 'ash', 'zsh', 'ksh', 'mksh', 'fish', 'csh', 'tcsh', 'busybox',
    'env', 'xargs', 'find', 'nohup', 'timeout', 'nice', 'ionice', 'setsid', 'stdbuf', 'chroot', 'unshare', 'nsenter',
    'runuser', 'su', 'sudo', 'pkexec', 'doas', 'script', 'watch', 'flock', 'expect', 'make',
    'awk', 'gawk', 'mawk', 'nodejs', 'tclsh', 'wish',
    'systemd-run', 'start-stop-daemon', 'setpriv', 'capsh', 'sg', 'newgrp', 'strace', 'ltrace', 'gdb',
    'vi', 'vim', 'nvim', 'ex', 'ed', 'emacs', 'less', 'more', 'man', 'rlwrap', 'socat', 'ssh',
    'julia', 'guile', 'Rscript', 'R', 'osascript', 'jshell', 'irb', 'git',
))
VERSIONED = re.compile(r'^(python|pypy|perl|ruby|node|lua|luajit|php|bun|deno|tclsh|wish)[0-9.]*$')


def is_runner(path):
    """True for a shell, a script interpreter, or a program whose job is to start another one."""
    name = os.path.basename(str(path or ''))
    return name in RUNNERS or bool(VERSIONED.match(name))


def _inside(path, roots):
    try:
        real = os.path.realpath(path)
    except (OSError, ValueError):
        return False
    for root in roots or ():
        if not root:
            continue
        base = os.path.realpath(root)
        if real == base or real.startswith(base.rstrip(os.sep) + os.sep):
            return True
    return False


def agent_path_arg(args, roots):
    """The first argument that names a file in a folder the agent can write, or None."""
    for arg in args:
        arg = str(arg)
        for part in (arg, arg.split('=', 1)[1] if '=' in arg else ''):
            if part.startswith('/') and _inside(part, roots):
                return arg
    return None


def check_root_argv(argv, finder, agent_roots=()):
    """(argv, '') when the command may be offered for approval, or (None, why not)."""
    a = [str(x) for x in (argv or [])]
    while a and a[0] in ('-n', '-S', '-E', '-H', '-b', '--'):
        a.pop(0)
    if not a or a[0].startswith('-'):
        return None, 'This request uses options AIME will not interpret.'
    found = finder(a[0])
    real = trusted_executable(found) if found else None
    if not real:
        return None, 'The program is not a system binary owned by root.'
    if is_runner(found) or is_runner(real) or is_runner(a[0]):
        return None, 'The program is a shell or an interpreter, so what it would run is not fixed by this command.'
    if agent_path_arg(a[1:], agent_roots):
        return None, 'The command names a file in a project folder, which the agent can change after you read this.'
    a[0] = real
    return a, ''


def resolve_root_argv(argv, finder, agent_roots=()):
    """Drop leading sudo flags, then keep the command only when it is a system binary that runs nothing else."""
    return check_root_argv(argv, finder, agent_roots)[0]


def command_size(argv):
    """What the approval dialog says about length, so a long tail is not a surprise."""
    a = list(argv or [])
    n = max(0, len(a) - 1)
    return '%d argument%s, %d characters in all.' % (n, '' if n == 1 else 's', sum(len(str(x)) for x in a) + n)


def remembered_sudo_argv(argv, helper=HELPER):
    """Absolute sudo, reading the password from stdin, without reusing a cached ticket."""
    if not argv or os.path.realpath(argv[0]) != os.path.realpath(helper) and os.path.abspath(argv[0]) != os.path.abspath(helper):
        raise ValueError('remembered password is only for the install helper')
    return ['/usr/bin/sudo', '-S', '-p', '', '-k', '--', *argv]


def flatpak_host_argv(argv):
    """The real host spawn binary, not the agent guard that sits earlier on PATH."""
    return ['/usr/bin/flatpak-spawn', '--host', *argv]


def clear_sudo_timestamp_argv():
    """Remove the timestamp a successful sudo would otherwise leave behind."""
    return ['/usr/bin/sudo', '-K']


def zero_buffer(buf):
    if isinstance(buf, bytearray):
        for i in range(len(buf)):
            buf[i] = 0
