#!/bin/sh
# Build cyberdeck-archive-keyring: the public signing key and the deb822
# source for the Cyberdeck OS apt repository. No private key is used here.
set -eu
ROOT="$(CDPATH='' cd -- "$(dirname "$0")" && pwd)"
VER=2026.12.04
NAME=cyberdeck-archive-keyring
OUT="${1:-${ROOT}}"
stage=$(mktemp -d)
trap 'rm -rf "${stage}"' EXIT
mkdir -p "${stage}/DEBIAN" \
	"${stage}/usr/share/keyrings" \
	"${stage}/etc/apt/sources.list.d" \
	"${stage}/usr/share/doc/${NAME}" \
	"${OUT}"
install -m 0644 "${ROOT}/cyberdeck-archive-keyring.gpg" \
	"${stage}/usr/share/keyrings/cyberdeck-archive-keyring.gpg"
install -m 0644 "${ROOT}/cyberdeck.sources" \
	"${stage}/etc/apt/sources.list.d/cyberdeck.sources"
install -m 0644 "${ROOT}/README.md" "${stage}/usr/share/doc/${NAME}/README.md"
echo /etc/apt/sources.list.d/cyberdeck.sources > "${stage}/DEBIAN/conffiles"
cat > "${stage}/DEBIAN/control" <<CTRL
Package: ${NAME}
Version: ${VER}
Section: misc
Priority: optional
Architecture: all
Maintainer: Cyberdeck OS <cyberdeck-os@users.noreply.github.com>
Description: Signing key and apt source for the Cyberdeck OS repository
 Installs the public key that signs https://venuspcs.github.io/cyberdeck-os/apt
 and a deb822 source file that points apt at it. Key fingerprint:
 959E F060 D247 80D5 2F7C  F61D F6F2 F37A 1B95 5730
CTRL
deb="${OUT}/${NAME}_${VER}_all.deb"
dpkg-deb --root-owner-group --build "${stage}" "${deb}" >/dev/null
echo "built ${deb}"
