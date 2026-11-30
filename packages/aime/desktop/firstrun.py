"""Facts for the first-run setup on a mainstream Linux distro.

The window offers the steps. Anything that changes the computer goes through
the allowlisted helper, which asks for the administrator password each time
unless the local remember switch is on. This module only reports what is
missing. It does not install packages or open firewall ports.
"""
from __future__ import annotations
import json
import os
import shutil
import subprocess
import sys

FIREWALL = (
    'Peer traffic stays off until you turn it on and pair both computers. '
    'If a firewall is on, allow TCP 8766 and UDP 8767 from your LAN only. '
    'Do not open those ports to the internet. AIME does not change firewall rules.'
)

APT = {'debian', 'ubuntu', 'linuxmint', 'mint', 'pop', 'zorin', 'elementary', 'neon', 'kali', 'raspbian'}
DNF = {'fedora', 'rhel', 'centos', 'nobara', 'rocky', 'almalinux'}
PACMAN = {'arch', 'manjaro', 'endeavouros', 'garuda', 'cachyos'}
ZYPPER = {'opensuse', 'opensuse-tumbleweed', 'opensuse-leap', 'opensuse-slowroll', 'sles', 'suse'}

POLKIT_GUIDE = {
    'apt': 'PolicyKit is not installed, so AIME cannot ask for your password. Install it, then start AIME again: sudo apt-get install -y polkitd pkexec',
    'dnf': 'polkit is not installed, so AIME cannot ask for your password. Install it, then start AIME again: sudo dnf install -y polkit',
    'pacman': 'polkit is not installed, so AIME cannot ask for your password. Install it, then start AIME again: sudo pacman -S --needed polkit',
    'zypper': 'polkit is not installed, so AIME cannot ask for your password. Install it, then start AIME again: sudo zypper install -y polkit',
    None: 'polkit and pkexec are not installed, so AIME cannot ask for your password. Install them with this distro\'s package manager, then start AIME again.',
}

PROBE = {
    'pkexec': 'command -v pkexec >/dev/null',
    'ollama': 'command -v ollama >/dev/null || test -x /usr/bin/ollama || test -x /usr/local/bin/ollama',
    'helper': 'test -x /usr/libexec/aime/aime-priv',
}


def parse_os_release(text):
    ident = ''
    like = []
    for line in (text or '').splitlines():
        if line.startswith('ID='):
            ident = line.split('=', 1)[1].strip().strip('"').strip("'").lower()
        elif line.startswith('ID_LIKE='):
            like = line.split('=', 1)[1].strip().strip('"').strip("'").lower().split()
    return {'id': ident, 'like': like}


def package_manager(info):
    ident = (info or {}).get('id') or ''
    like = set((info or {}).get('like') or [])
    if ident in ZYPPER or like & {'suse', 'opensuse', 'sles'}:
        return 'zypper'
    if ident in PACMAN or 'arch' in like:
        return 'pacman'
    if ident in DNF or like & {'fedora', 'rhel'}:
        return 'dnf'
    if ident in APT or like & {'debian', 'ubuntu'}:
        return 'apt'
    return None


def swap_present(text):
    rows = [line for line in (text or '').splitlines()[1:] if line.strip()]
    return len(rows) > 0


def build_report(*, os_release, swaps, have_polkit, have_ollama, have_helper):
    info = parse_os_release(os_release)
    mgr = package_manager(info)
    present = swap_present(swaps)
    steps = []
    if not have_helper:
        steps.append({'id': 'helper', 'title': 'Install the host helper', 'priv': True})
    if not present:
        steps.append({'id': 'zram', 'title': 'Turn on compressed swap', 'priv': True})
    if not have_ollama:
        steps.append({'id': 'ollama', 'title': 'Install Ollama on this computer', 'priv': True})
    steps.append({'id': 'firewall', 'title': 'Firewall guidance', 'priv': False, 'text': FIREWALL})
    return {
        'ok': True,
        'distro': info['id'],
        'manager': mgr,
        'polkit': bool(have_polkit),
        'polkitGuidance': '' if have_polkit else POLKIT_GUIDE.get(mgr, POLKIT_GUIDE[None]),
        'swap': present,
        'zramOffer': not present,
        'ollama': bool(have_ollama),
        'helper': bool(have_helper),
        'firewall': FIREWALL,
        'steps': steps,
    }


def in_flatpak():
    return os.environ.get('AIME_FLATPAK') == '1' or os.path.exists('/.flatpak-info')


def read_os_release():
    for path in ('/run/host/os-release', '/etc/os-release'):
        try:
            with open(path, encoding='utf-8') as fh:
                return fh.read()
        except OSError:
            continue
    return ''


def read_swaps():
    try:
        with open('/proc/swaps', encoding='utf-8') as fh:
            return fh.read()
    except OSError:
        return ''


def command_exists(name):
    script = PROBE.get(name)
    if not script:
        return False
    if in_flatpak():
        try:
            proc = subprocess.run(
                ['flatpak-spawn', '--host', 'sh', '-c', script],
                capture_output=True, timeout=10,
            )
            return proc.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False
    if name == 'helper':
        return os.path.isfile('/usr/libexec/aime/aime-priv') and os.access('/usr/libexec/aime/aime-priv', os.X_OK)
    if name == 'ollama':
        return bool(shutil.which('ollama') or os.path.isfile('/usr/bin/ollama') or os.path.isfile('/usr/local/bin/ollama'))
    return bool(shutil.which(name))


def collect(overrides=None):
    facts = {
        'os_release': read_os_release(),
        'swaps': read_swaps(),
        'have_polkit': command_exists('pkexec'),
        'have_ollama': command_exists('ollama'),
        'have_helper': command_exists('helper'),
    }
    if overrides:
        facts.update(overrides)
    return build_report(**facts)


def main(argv):
    expect = None
    args = list(argv[1:])
    if '--expect-manager' in args:
        i = args.index('--expect-manager')
        expect = args[i + 1] if i + 1 < len(args) else ''
    report = collect()
    if '--check' in args:
        print(json.dumps(report, indent=2))
        if expect and report.get('manager') != expect:
            print('expected package manager %s, got %s' % (expect, report.get('manager')), file=sys.stderr)
            return 1
        if report.get('distro') and not report.get('manager'):
            print('known distro has no package manager mapping', file=sys.stderr)
            return 1
        if not report.get('polkit') and not report.get('polkitGuidance'):
            return 1
        return 0
    print(json.dumps(report, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
