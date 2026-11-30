"""Resolve programs AIME may run as root.

A name is never taken from PATH. Only a root-owned executable whose real path
sits in a system directory is accepted, so a writable copy earlier on PATH
cannot be the program the password dialog runs.
"""
from __future__ import annotations
import os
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


def resolve_root_argv(argv, finder):
    """Drop leading sudo flags, then keep the command only when it is a system binary."""
    a = list(argv or [])
    while a and a[0] in ('-n', '-S', '-E', '-H', '-b', '--'):
        a.pop(0)
    if not a or str(a[0]).startswith('-'):
        return None
    found = finder(a[0])
    if not found:
        return None
    real = trusted_executable(found)
    if not real:
        return None
    a[0] = real
    return a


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
