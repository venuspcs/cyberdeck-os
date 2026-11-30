"""Tell the user when a large model has no zram or swap.

AIME never enables zram. On Cyberdeck OS the button opens the system toggle,
which asks for the administrator password itself. On any other distro the
button only shows that distro's install command.
"""
from __future__ import annotations
import os, shutil, subprocess

HINT = 'No zram or swap is on. A large model is more likely to be killed.'
TOGGLE = '/usr/bin/cyberdeck-zram'
CONF_SNIPPET = (
    'Write /etc/systemd/zram-generator.conf with:\n'
    '[zram0]\n'
    'zram-size = ram / 2\n'
    'compression-algorithm = zstd\n'
    'swap-priority = 100'
)


def os_release_text():
    for path in ('/run/host/os-release', '/etc/os-release'):
        try:
            with open(path, encoding='utf-8') as fh:
                return fh.read()
        except OSError:
            continue
    return ''


def on_os(text=None, toggle_exists=None):
    body = os_release_text() if text is None else text
    if toggle_exists is None:
        toggle_exists = os.path.isfile(TOGGLE)
    return bool(toggle_exists) or 'Cyberdeck OS' in body


def install_command(text):
    ident = ''
    like = ''
    for line in (text or '').splitlines():
        if line.startswith('ID='):
            ident = line.split('=', 1)[1].strip().strip('"').lower()
        elif line.startswith('ID_LIKE='):
            like = line.split('=', 1)[1].strip().strip('"').lower()
    blob = set((ident + ' ' + like).split())
    if blob & {'fedora', 'rhel', 'centos', 'nobara'}:
        return 'sudo dnf install -y zram-generator'
    if blob & {'arch', 'manjaro', 'endeavouros'}:
        return 'sudo pacman -S --needed zram-generator'
    if blob & {'opensuse', 'suse', 'sles', 'opensuse-tumbleweed', 'opensuse-leap'}:
        return 'sudo zypper install -y zram-generator'
    if blob & {'debian', 'ubuntu', 'linuxmint', 'pop'}:
        return 'sudo apt-get install -y systemd-zram-generator'
    return 'Install the zram-generator package for this distro'


def in_flatpak():
    return os.environ.get('AIME_FLATPAK') == '1' or os.path.exists('/.flatpak-info')


def toggle_argv(flatpak=False, have_konsole=True):
    """Fixed argv. No shell, no privilege tool, no process signals."""
    cmd = ['/usr/bin/konsole', '-e', TOGGLE] if have_konsole else [TOGGLE]
    if flatpak:
        spawn = shutil.which('flatpak-spawn') or '/usr/bin/flatpak-spawn'
        return [spawn, '--host', '--env=LD_LIBRARY_PATH=', '--env=LD_PRELOAD=', '--', *cmd]
    return cmd


def launch_toggle():
    argv = toggle_argv(in_flatpak(), bool(shutil.which('konsole') or os.path.isfile('/usr/bin/konsole')))
    return subprocess.Popen(argv, start_new_session=True)


def open_settings(parent=None):
    from PyQt6.QtWidgets import QMessageBox
    if on_os():
        try:
            launch_toggle()
            return
        except OSError:
            pass
    cmd = install_command(os_release_text())
    QMessageBox.information(
        parent, 'AIME',
        HINT + '\n\n' + cmd + '\n\n' + CONF_SNIPPET + '\n\nAIME does not turn zram on. The command asks for your password.',
    )
