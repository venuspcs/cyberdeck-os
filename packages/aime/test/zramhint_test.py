"""Zram hint: AIME shows a command or opens the OS toggle. It does not enable zram."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'desktop'))
import zramhint

fails = 0

def ok(c, m):
    global fails
    print(('ok   ' if c else 'FAIL ') + m)
    fails += 0 if c else 1

deb = 'NAME="Debian GNU/Linux"\nID=debian\nID_LIKE=debian\n'
fed = 'NAME="Fedora Linux"\nID=fedora\n'
arch = 'NAME="Arch Linux"\nID=arch\n'
deck = 'NAME="Cyberdeck OS"\nID=debian\nID_LIKE=debian\n'
ok(zramhint.install_command(deb) == 'sudo apt-get install -y systemd-zram-generator', 'Debian gets apt')
ok(zramhint.install_command(fed) == 'sudo dnf install -y zram-generator', 'Fedora gets dnf')
ok(zramhint.install_command(arch) == 'sudo pacman -S --needed zram-generator', 'Arch gets pacman')
ok(zramhint.on_os(deck, toggle_exists=False), 'Cyberdeck OS is recognized from os-release')
ok(not zramhint.on_os(deb, toggle_exists=False), 'another Debian is not treated as Cyberdeck OS')
ok(zramhint.on_os(deb, toggle_exists=True), 'the installed toggle is enough')
argv = zramhint.toggle_argv(flatpak=True, have_konsole=True)
ok(argv[1:5] == ['--host', '--env=LD_LIBRARY_PATH=', '--env=LD_PRELOAD=', '--'], 'host spawn is a fixed prefix')
ok(argv[-3:] == ['/usr/bin/konsole', '-e', zramhint.TOGGLE], 'the only program opened is the toggle')
flat = ' '.join(argv)
ok('sudo' not in flat and ' kill ' not in flat and 'sh -c' not in flat, 'the toggle argv is not a privilege or signal command')
src = open(zramhint.__file__, encoding='utf-8').read()
ok('systemctl' not in src and 'zram-apply' not in src, 'AIME does not apply the zram config itself')
print('PASS zram hint' if not fails else 'FAIL zram hint')
sys.exit(1 if fails else 0)
