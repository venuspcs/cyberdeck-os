#!/bin/sh
# Put the Cyberdeck Password Manager 1.0.0 Debian packages into the signed Cyberdeck apt repository.
# The packages are the exact files published on the venuspcs/cyberdeck-password-manager v1.0.0 release.
# They are downloaded from that release (or copied from DEB_DIR when it is given), and each one is
# checked against its published SHA-256 before it goes into the repository.
#
#   packages/cyberdeck-password-manager/build-deb.sh OUTDIR [DEB_DIR]
set -eu
OUT="${1:?usage: build-deb.sh OUTDIR [DEB_DIR]}"
DEB_DIR="${2:-}"
VER=1.0.0
BASE="https://github.com/venuspcs/cyberdeck-password-manager/releases/download/v${VER}"
mkdir -p "${OUT}"
sha_for() {
	case "$1" in
		amd64) echo d653ee843e8fa98b30cc18ec4eb755f36d087b30aa11b397aef80e3160d47277 ;;
		arm64) echo 630f3b78f79250275acde5d460d588c9560f3d68819dbdd6969122ea6bf1798f ;;
	esac
}
for arch in amd64 arm64; do
	deb="cyberdeck-password-manager_${VER}_${arch}.deb"
	if [ -n "${DEB_DIR}" ]; then
		cp "${DEB_DIR}/${deb}" "${OUT}/${deb}"
	else
		curl -fsSL --retry 3 -o "${OUT}/${deb}" "${BASE}/${deb}"
	fi
	got=$(sha256sum "${OUT}/${deb}" | cut -d' ' -f1)
	if [ "${got}" != "$(sha_for "${arch}")" ]; then
		echo "SHA-256 mismatch for ${deb}: ${got}" >&2
		exit 1
	fi
	echo "checked ${deb}"
done
