"""Place the allowlisted install helper on the host when it is missing.

The Flatpak bundle carries the helper and its policy. Installing them asks
for the administrator password once, through the same approval path as any
other host command. After that, each use asks again unless the user turned
on the local remember switch for install, update, and repair.
"""
from __future__ import annotations
import base64
import os


# Only folders that this user cannot write. The helper copied from here runs as root,
# so an environment variable or a folder in the home directory must not choose it.
SYSTEM_SHARES = ('/app/share/aime', '/usr/share/aime', '/usr/lib/aime/host')


def _read_only_mount(path):
    try:
        return bool(os.statvfs(path).f_flag & os.ST_RDONLY)
    except (OSError, AttributeError):
        return False


def trusted_share(folder):
    """True when FOLDER and the helper files in it are real, root-owned (or on a read-only
    mount such as the Flatpak /app) and not writable by group or others."""
    import stat
    paths = [folder, os.path.join(folder, 'aime-priv'), os.path.join(folder, 'io.github.venuspcs.AIME.policy')]
    ro = _read_only_mount(folder)
    for i, path in enumerate(paths):
        try:
            st = os.lstat(path)
        except OSError:
            return False
        if stat.S_ISLNK(st.st_mode):
            return False
        if i == 0 and not stat.S_ISDIR(st.st_mode):
            return False
        if i > 0 and not stat.S_ISREG(st.st_mode):
            return False
        if not ro and (st.st_uid != 0 or st.st_mode & 0o022):
            return False
    return True


def bundled_dir():
    """The first trusted system folder that carries the helper, or None."""
    for folder in SYSTEM_SHARES:
        if trusted_share(folder):
            return folder
    return None


def build_setup_script(helper_text, policy_text):
    """A root script that installs only the helper and its policy."""
    helper_b64 = base64.b64encode(helper_text.encode()).decode()
    policy_b64 = base64.b64encode(policy_text.encode()).decode()
    return f'''#!/bin/sh
set -eu
if [ "$(id -u)" -ne 0 ]; then
  echo "This installer must run as root." >&2
  exit 1
fi
install -d -m 0755 /usr/libexec/aime /usr/share/polkit-1/actions
base64 -d > /usr/libexec/aime/aime-priv <<'EOF'
{helper_b64}
EOF
chmod 0755 /usr/libexec/aime/aime-priv
chown root:root /usr/libexec/aime/aime-priv
base64 -d > /usr/share/polkit-1/actions/io.github.venuspcs.AIME.policy <<'EOF'
{policy_b64}
EOF
chmod 0644 /usr/share/polkit-1/actions/io.github.venuspcs.AIME.policy
chown root:root /usr/share/polkit-1/actions/io.github.venuspcs.AIME.policy
'''


def install_purpose(script):
    """What the password dialog is for. The system prompt may only say /bin/sh."""
    import hashlib
    digest = hashlib.sha256(script.encode()).hexdigest()
    return {
        'source': 'user',
        'feature': 'Install the AIME helper',
        'action': '/bin/sh -c <installer> sha256=' + digest,
        'why': 'Copy the allowlisted AIME helper and its policy onto this computer. The system dialog may only say /bin/sh. This sha256 is the script it runs.',
    }


def privileged_argv(script):
    """Run the installer as an argument, not as a file the user can replace."""
    if not script.startswith('#!/bin/sh') or '\0' in script:
        raise ValueError('refusing installer')
    return ['/bin/sh', '-c', script]


def ensure_host_helper(run_privileged, *, present, in_flatpak=False, share=None, dest_dir=None):
    """Install the helper if it is missing. Returns True when it is usable.

    run_privileged is called without a remembered password, so this step
    always asks. The script is an argument of /bin/sh, so another process
    cannot swap a file between the write and the password prompt.
    """
    if present():
        return True
    folder = share or bundled_dir()   # share is for tests only; the app never passes it
    if not folder:
        return False
    helper = os.path.join(folder, 'aime-priv')
    policy = os.path.join(folder, 'io.github.venuspcs.AIME.policy')
    if not (os.path.isfile(helper) and os.path.isfile(policy)):
        return False
    script = build_setup_script(open(helper).read(), open(policy).read())
    code, _out = run_privileged(privileged_argv(script))
    return code == 0 and present()
