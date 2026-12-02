#!/bin/sh
# Install the AIME host helper and its polkit policy.
# One administrator password, through pkexec. No sudoers rule is written.
# After this, the helper still asks for the password every time, unless
# AIME's own Remember-password timer is active for an allowlisted action.
set -eu

here=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
helper=$here/aime-priv
policy=$here/io.github.venuspcs.AIME.policy

if [ ! -f "$helper" ] || [ ! -f "$policy" ]; then
	echo "install-aime-priv: helper files must sit next to this script" >&2
	exit 1
fi

if [ "$(id -u)" -ne 0 ]; then
	exec pkexec "$here/install-aime-priv.sh"
fi

install -d -m 0755 /usr/libexec/aime
install -m 0755 -o root -g root "$helper" /usr/libexec/aime/aime-priv
install -d -m 0755 /usr/share/polkit-1/actions
install -m 0644 -o root -g root "$policy" /usr/share/polkit-1/actions/io.github.venuspcs.AIME.policy
echo "Installed /usr/libexec/aime/aime-priv"
