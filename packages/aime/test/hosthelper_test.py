"""The bundled helper installs only itself, and only after a password prompt."""
import base64, os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'desktop'))
from hosthelper import build_setup_script, ensure_host_helper, privileged_argv

root = os.path.join(os.path.dirname(__file__), '..', 'host')
helper = open(os.path.join(root, 'aime-priv')).read()
policy = open(os.path.join(root, 'io.github.venuspcs.AIME.policy')).read()
script = build_setup_script(helper, policy)
assert '/usr/libexec/aime/aime-priv' in script
assert '/usr/share/polkit-1/actions/io.github.venuspcs.AIME.policy' in script
assert 'NOPASSWD' not in script and 'sudo' not in script
decoded = base64.b64decode(script.split("<<'EOF'\n", 1)[1].split('\nEOF', 1)[0]).decode()
assert decoded == helper

calls = []
ran = {'ok': False}
def run(argv):
    calls.append(argv)
    assert argv[0] == '/bin/sh' and argv[1] == '-c'
    assert not argv[0].endswith('.sh')
    assert '/usr/libexec/aime/aime-priv' in argv[2]
    ran['ok'] = True
    return 0, ''

with tempfile.TemporaryDirectory() as tmp:
    def is_present():
        return ran['ok']
    assert ensure_host_helper(run, present=lambda: True, share=root, dest_dir=tmp) is True
    assert calls == []
    assert ensure_host_helper(run, present=is_present, share=root, dest_dir=tmp) is True
    assert len(calls) == 1
    assert calls[0] == privileged_argv(calls[0][2])
    again = []
    assert ensure_host_helper(lambda argv: again.append(argv) or (0, ''), present=lambda: True, share=root) is True
    assert again == []

print('PASS host helper')
