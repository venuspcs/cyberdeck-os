#!/bin/sh
# Copy the Cyberdeck Password Manager 1.0.0 Debian packages into the signed Cyberdeck apt repository.
# The packages are the exact files published on the venuspcs/cyberdeck-password-manager v1.0.0 release,
# and each one is checked against its published SHA-256 before it goes into the repository.
#
#   packages/cyberdeck-password-manager/build-deb.sh OUTDIR
set -eu
ROOT="$(CDPATH='' cd -- "$(dirname "$0")" && pwd)"
OUT="${1:?usage: build-deb.sh OUTDIR}"
mkdir -p "${OUT}"
check() {
	got=$(sha256sum "$1" | cut -d' ' -f1)
	if [ "${got}" != "$2" ]; then
		echo "SHA-256 mismatch for $1: ${got}" >&2
		exit 1
	fi
}
check "${ROOT}/cyberdeck-password-manager_1.0.0_amd64.deb" d653ee843e8fa98b30cc18ec4eb755f36d087b30aa11b397aef80e3160d47277
check "${ROOT}/cyberdeck-password-manager_1.0.0_arm64.deb" 630f3b78f79250275acde5d460d588c9560f3d68819dbdd6969122ea6bf1798f
cp "${ROOT}/cyberdeck-password-manager_1.0.0_amd64.deb" "${ROOT}/cyberdeck-password-manager_1.0.0_arm64.deb" "${OUT}/"
echo "copied Cyberdeck Password Manager 1.0.0 packages to ${OUT}"
