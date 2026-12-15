"""AIME 1.2.0 hardening on top of the reported fixes.
The host helper is copied only from a root-owned or read-only system folder, never from
AIME_SHARE or the home folder; the GUI test hook is off in an installed copy; more runners are refused.
The desktop side refuses a runtime folder that is a link, someone else's, or open to others."""
import os
import shutil
import stat
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'desktop'))
fails = 0
def ok(cond, msg):
    global fails
    print(('ok   ' if cond else 'FAIL ') + msg)
    fails += 0 if cond else 1

tmp = tempfile.mkdtemp()

# ---- host helper source
import hosthelper
share = os.path.join(tmp, 'share'); os.makedirs(share)
shutil.copy(os.path.join(HERE, '..', 'host', 'aime-priv'), share)
shutil.copy(os.path.join(HERE, '..', 'host', 'io.github.venuspcs.AIME.policy'), share)
os.environ['AIME_SHARE'] = share
ok(hosthelper.bundled_dir() != share, 'AIME_SHARE no longer chooses the helper source')
ok(not hosthelper.trusted_share(share) or os.getuid() == 0, 'a folder this user owns is not a trusted helper source')
ok(not hosthelper.trusted_share(os.path.join(HERE, '..', 'host')) or os.getuid() == 0, 'the source tree is not a trusted helper source')
link = os.path.join(tmp, 'linkshare'); os.symlink('/usr/share', link)
ok(not hosthelper.trusted_share(link), 'a linked folder is not trusted')
ok(set(hosthelper.SYSTEM_SHARES) == {'/app/share/aime', '/usr/share/aime', '/usr/lib/aime/host'}, 'only system folders are searched')
ok(not hasattr(hosthelper, 'stage_script') and not hasattr(hosthelper, 'host_spawn'), 'nothing writes the installer into ~/.local/share/aime')
called = []
ok(hosthelper.ensure_host_helper(lambda argv: called.append(argv) or (0, ''), present=lambda: False) in (False, True) and (not called or hosthelper.bundled_dir()), 'with no trusted folder nothing is offered for root')
del os.environ['AIME_SHARE']

# ---- root command runners
from trustexe import is_runner
for name in ('systemd-run', 'setpriv', 'capsh', 'strace', 'gdb', 'vim', 'less', 'git', 'perl5.36', 'luajit', 'deno', 'bun', 'python3.13', 'ruby3.2'):
    ok(is_runner('/usr/bin/' + name), '%s is refused as a root command' % name)
for name in ('apt-get', 'dnf', 'pacman', 'flatpak', 'systemctl', 'mkswap'):
    ok(not is_runner('/usr/bin/' + name), '%s is still allowed' % name)

# ---- GUI test hook
import importlib.util
src = open(os.path.join(HERE, '..', 'desktop', 'aime_gui.py')).read()
ok("os.environ.get('AIME_GUI_SCRIPT') and dev_tree()" in src, 'the GUI script hook is gated on dev_tree()')
ok("os.environ.get('AIME_PRIV_HELPER'" not in src, 'there is no helper path override')
copy = os.path.join(tmp, '.local', 'opt', 'aime', 'desktop'); os.makedirs(copy)
start = src.index('def dev_tree():'); end = src.index('\n\n', start)
ns = {'os': os, '__file__': os.path.join(copy, 'aime_gui.py')}
exec(src[start:end], ns)
ok(ns['dev_tree']() is False, 'an install.sh copy (~/.local/opt/aime) does not take the test hook')
ns['__file__'] = '/app/lib/aime/desktop/aime_gui.py'
ok(ns['dev_tree']() is False, 'the Flatpak copy does not take the test hook')

# ---- desktop runtime folder
import localapi
run = os.path.join(tmp, 'run'); os.makedirs(os.path.join(run, 'aime'), mode=0o700); os.chmod(run, 0o700); os.chmod(os.path.join(run, 'aime'), 0o700)
os.environ['XDG_RUNTIME_DIR'] = run
ok(localapi.trusted_runtime() == os.path.join(run, 'aime'), 'a private runtime folder is used')
os.chmod(os.path.join(run, 'aime'), 0o755)
ok(localapi.trusted_runtime() == '' and localapi.socket_path() == '' and localapi.session_token() == '', 'a runtime folder open to others is refused')
os.chmod(os.path.join(run, 'aime'), 0o700)
os.rename(os.path.join(run, 'aime'), os.path.join(run, 'real')); os.symlink(os.path.join(run, 'real'), os.path.join(run, 'aime'))
ok(localapi.trusted_runtime() == '', 'a linked runtime folder is refused')

print('PASS 1.2.0 hardening' if not fails else 'FAIL 1.2.0 hardening')
sys.exit(1 if fails else 0)
