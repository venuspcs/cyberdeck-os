"""Place the allowlisted install helper on the host when it is missing.

The Flatpak bundle carries the helper and its policy. Installing them asks
for the administrator password once, through the same approval path as any
other host command. After that, each use asks again unless the user turned
on the local remember switch for install, update, and repair.
"""
from __future__ import annotations
import base64
import os
import subprocess


def bundled_dir():
    env = os.environ.get('AIME_SHARE')
    if env and os.path.isfile(os.path.join(env, 'aime-priv')):
        return env
    flatpak = '/app/share/aime'
    if os.path.isfile(os.path.join(flatpak, 'aime-priv')):
        return flatpak
    return os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'host'))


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


def stage_script(script, *, spawn=None, dest_dir=None):
    """Write the installer where the host can run it. Returns its path."""
    if spawn is not None:
        proc = spawn(script.encode())
        path = (proc.stdout or b'').decode().strip().splitlines()[-1]
        if proc.returncode != 0 or not path.startswith('/'):
            raise RuntimeError('could not stage the installer on the host')
        return path
    folder = dest_dir or os.path.join(os.path.expanduser('~'), '.local', 'share', 'aime')
    os.makedirs(folder, mode=0o700, exist_ok=True)
    path = os.path.join(folder, 'setup-aime-priv.sh')
    with open(path, 'w') as fh:
        fh.write(script)
    os.chmod(path, 0o700)
    return path


def host_spawn(script_bytes):
    return subprocess.run(
        ['flatpak-spawn', '--host', 'sh', '-c',
         'd="$HOME/.local/share/aime"; mkdir -p "$d"; cat > "$d/setup-aime-priv.sh"; chmod 700 "$d/setup-aime-priv.sh"; printf "%s\\n" "$d/setup-aime-priv.sh"'],
        input=script_bytes, capture_output=True, timeout=30,
    )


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


def ensure_host_helper(run_privileged, *, present, in_flatpak=False, share=None, spawn=None, dest_dir=None):
    """Install the helper if it is missing. Returns True when it is usable.

    run_privileged is called without a remembered password, so this step
    always asks. The script is an argument of /bin/sh, so another process
    cannot swap a file between the write and the password prompt.
    """
    if present():
        return True
    folder = share or bundled_dir()
    helper = os.path.join(folder, 'aime-priv')
    policy = os.path.join(folder, 'io.github.venuspcs.AIME.policy')
    if not (os.path.isfile(helper) and os.path.isfile(policy)):
        return False
    script = build_setup_script(open(helper).read(), open(policy).read())
    code, _out = run_privileged(privileged_argv(script))
    return code == 0 and present()
