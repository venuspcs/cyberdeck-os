#!/bin/sh
# The image and the .deb ship the same helper. Neither adds a sudoers rule.
set -eu
here=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
root=$(CDPATH= cd -- "$here/../../.." && pwd)
host=$root/packages/aime/host
policy=$(cat "$host/io.github.venuspcs.AIME.policy")
helper=$(cat "$host/aime-priv")
config=$(cat "$root/build/amd64/auto/config")
install_sh=$(cat "$host/install-aime-priv.sh")

printf '%s\n' "$policy" | grep -q '<allow_any>no</allow_any>'
printf '%s\n' "$policy" | grep -q '<allow_active>auth_admin</allow_active>'
printf '%s\n' "$policy" | grep -q '/usr/libexec/aime/aime-priv'
if printf '%s\n' "$policy" | grep -E -q 'allow_any>yes|NOPASSWD'; then
	echo 'policy must require a password' >&2
	exit 1
fi
if printf '%s\n' "$helper" "$install_sh" | grep -q 'NOPASSWD\|/etc/sudoers'; then
	echo 'helper install must not add a sudoers rule' >&2
	exit 1
fi
printf '%s\n' "$config" | grep -q 'usr/libexec/aime/aime-priv'
printf '%s\n' "$config" | grep -q 'io.github.venuspcs.AIME.policy'
printf '%s\n' "$helper" | grep -q 'update-flatpak'
printf '%s\n' "$helper" | grep -q 'repair-flatpak'
printf '%s\n' "$helper" | grep -q 'install-prereqs'
printf '%s\n' "$helper" | grep -q 'setup-zram'
printf '%s\n' "$helper" | grep -q 'install-ollama'
printf '%s\n' "$helper" | grep -q 'swap already present'
needle=$(printf '%s%s' 'cyber' 'deck')
if printf '%s\n' "$helper" | grep -q "/usr/libexec/${needle}\|${needle}-"; then
	echo 'helper must not call OS-only paths' >&2
	exit 1
fi
empty=$(mktemp)
printf '%s\n' 'Filename Type Size Used Priority' > "$empty"
out=$(AIME_PRIV_TEST=1 AIME_PM=dnf AIME_SWAPS="$empty" "$host/aime-priv" setup-zram)
printf '%s\n' "$out" | grep -q 'would-zram dnf zram-generator'
busy=$(mktemp)
printf '%s\n' 'Filename Type Size Used Priority' '/dev/zram0 partition 1 0 100' > "$busy"
out=$(AIME_PRIV_TEST=1 AIME_PM=apt AIME_SWAPS="$busy" "$host/aime-priv" setup-zram)
printf '%s\n' "$out" | grep -q 'swap already present'
out=$(AIME_PRIV_TEST=1 AIME_PM=pacman "$host/aime-priv" install-prereqs podman)
printf '%s\n' "$out" | grep -q 'would-install pacman podman'
out=$(AIME_PRIV_TEST=1 AIME_PM=apt "$host/aime-priv" install-ollama)
printf '%s\n' "$out" | grep -q 'would-ollama apt'
rm -f "$empty" "$busy"

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
deb=$("$host/build-deb.sh" 1.0.0 "$tmp/aime-priv_1.0.0_all.deb")
dpkg-deb -c "$deb" | grep -q './usr/libexec/aime/aime-priv'
dpkg-deb -c "$deb" | grep -q './usr/share/polkit-1/actions/io.github.venuspcs.AIME.policy'
if dpkg-deb -c "$deb" | grep -q 'sudoers'; then
	echo 'package contains a sudoers file' >&2
	exit 1
fi
dpkg-deb -x "$deb" "$tmp/root"
grep -q 'auth_admin' "$tmp/root/usr/share/polkit-1/actions/io.github.venuspcs.AIME.policy"
test -x "$tmp/root/usr/libexec/aime/aime-priv"
echo PASS aime-priv package
