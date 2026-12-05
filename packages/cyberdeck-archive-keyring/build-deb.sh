#!/bin/sh
# Build cyberdeck-archive-keyring: the public signing key and the deb822
# source for the Cyberdeck OS apt repository. No private key is used here.
set -eu
ROOT="$(CDPATH='' cd -- "$(dirname "$0")" && pwd)"
VER=2026.12.05
NAME=cyberdeck-archive-keyring
OUT="${1:-${ROOT}}"
stage=$(mktemp -d)
trap 'rm -rf "${stage}"' EXIT
mkdir -p "${stage}/DEBIAN" \
	"${stage}/usr/share/keyrings" \
	"${stage}/etc/apt/sources.list.d" \
	"${stage}/etc/apt/preferences.d" \
	"${stage}/usr/share/doc/${NAME}" \
	"${OUT}"
install -m 0644 "${ROOT}/cyberdeck-archive-keyring.gpg" \
	"${stage}/usr/share/keyrings/cyberdeck-archive-keyring.gpg"
install -m 0644 "${ROOT}/cyberdeck.sources" \
	"${stage}/etc/apt/sources.list.d/cyberdeck.sources"
install -m 0644 "${ROOT}/cyberdeck-archive.pref" \
	"${stage}/etc/apt/preferences.d/cyberdeck-archive.pref"
install -m 0644 "${ROOT}/README.md" "${stage}/usr/share/doc/${NAME}/README.md"
cat > "${stage}/usr/share/doc/${NAME}/copyright" <<'COPY'
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: cyberdeck-archive-keyring
Files: *
Copyright: 2026 Cyberdeck OS maintainers
License: GPL-3
 On Debian systems, the complete text of the GNU General Public
 License version 3 can be found in /usr/share/common-licenses/GPL-3.
 The key file is public data for the Cyberdeck OS apt repository.
COPY
expect=959EF060D24780D52F7CF61DF6F2F37A1B955730
got=$(gpg --show-keys --with-colons "${stage}/usr/share/keyrings/cyberdeck-archive-keyring.gpg" \
	| awk -F: '/^pub:/{keys++} /^fpr:/ && !seen {first=$10; seen=1} END {if (keys==1) print first}')
if [ "${got}" != "${expect}" ]; then
	echo "archive keyring must contain exactly one key, fingerprint ${expect} (got ${got:-none})" >&2
	exit 1
fi
printf '%s\n' /etc/apt/sources.list.d/cyberdeck.sources \
	/etc/apt/preferences.d/cyberdeck-archive.pref > "${stage}/DEBIAN/conffiles"
cat > "${stage}/DEBIAN/control" <<CTRL
Package: ${NAME}
Version: ${VER}
Section: misc
Priority: optional
Architecture: all
Maintainer: Cyberdeck OS <cyberdeck-os@users.noreply.github.com>
Description: Signing key and apt source for the Cyberdeck OS repository
 Installs the public key that signs https://venuspcs.github.io/cyberdeck-os/apt
 and a deb822 source file that points apt at it. The same package
 pins that origin above Debian so Cyberdeck packages win. Key fingerprint:
 959E F060 D247 80D5 2F7C  F61D F6F2 F37A 1B95 5730
CTRL
deb="${OUT}/${NAME}_${VER}_all.deb"
dpkg-deb --root-owner-group --build "${stage}" "${deb}" >/dev/null
echo "built ${deb}"
