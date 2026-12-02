"""First-run planning for mainstream distros. No package is installed."""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'desktop'))
import firstrun

fails = 0

def ok(cond, msg):
    global fails
    print(('ok   ' if cond else 'FAIL ') + msg)
    fails += 0 if cond else 1

def release(ident, like=''):
    text = 'ID=%s\n' % ident
    if like:
        text += 'ID_LIKE=%s\n' % like
    return text

SWAPS_ON = 'Filename Type Size Used Priority\n/dev/zram0 partition 8000000 0 100\n'
SWAPS_OFF = 'Filename Type Size Used Priority\n'

def report(ident, like='', swaps=SWAPS_OFF, polkit=True, ollama=False, helper=False):
    return firstrun.build_report(
        os_release=release(ident, like), swaps=swaps,
        have_polkit=polkit, have_ollama=ollama, have_helper=helper,
    )

for ident, like, mgr in (
    ('ubuntu', 'debian', 'apt'),
    ('debian', '', 'apt'),
    ('linuxmint', 'ubuntu debian', 'apt'),
    ('zorin', 'ubuntu debian', 'apt'),
    ('pop', 'ubuntu debian', 'apt'),
    ('fedora', '', 'dnf'),
    ('arch', '', 'pacman'),
    ('opensuse-tumbleweed', 'opensuse suse', 'zypper'),
):
    got = report(ident, like)
    ok(got['manager'] == mgr, '%s uses %s' % (ident, mgr))

bare = report('ubuntu', 'debian', polkit=False)
ok('apt-get install -y polkitd pkexec' in bare['polkitGuidance'], 'Ubuntu names the polkit packages')
ok(bare['zramOffer'] is True, 'no swap means compressed swap is offered')
ok(any(s['id'] == 'zram' for s in bare['steps']), 'zram is a step')
ok(any(s['id'] == 'ollama' for s in bare['steps']), 'missing Ollama is a step')
ok(any(s['id'] == 'helper' for s in bare['steps']), 'missing helper is a step')

ready = report('fedora', swaps=SWAPS_ON, ollama=True, helper=True)
ok(ready['zramOffer'] is False, 'existing swap is left alone')
ok(all(s['id'] == 'firewall' for s in ready['steps']), 'only firewall guidance remains')
ok('8766' in ready['firewall'] and 'internet' in ready['firewall'], 'firewall text names the peer ports')
ok('does not change firewall' in ready['firewall'], 'firewall rules are not applied by AIME')

fed = report('fedora', polkit=False)
ok('dnf install -y polkit' in fed['polkitGuidance'], 'Fedora names polkit')
arch = report('arch', polkit=False)
ok('pacman -S --needed polkit' in arch['polkitGuidance'], 'Arch names polkit')

print('PASS first-run' if not fails else 'FAIL first-run')
sys.exit(1 if fails else 0)
