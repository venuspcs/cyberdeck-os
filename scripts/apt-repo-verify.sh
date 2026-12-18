#!/bin/sh
# Check a Cyberdeck OS apt repository with only the public key.
#
#   scripts/apt-repo-verify.sh [BASE]
#
# BASE is a local tree (build/apt-repo/site/apt) or a URL
# (https://venuspcs.github.io/cyberdeck-os/apt). Checks the InRelease and
# Release.gpg signatures, then the Packages hash and every .deb hash.
set -eu
REPO="$(CDPATH='' cd -- "$(dirname "$0")/.." && pwd)"
BASE="${1:-${REPO}/build/apt-repo/site/apt}"
KEYRING="${KEYRING:-${REPO}/packages/cyberdeck-archive-keyring/cyberdeck-archive-keyring.gpg}"
SUITE=trixie
tmp=$(mktemp -d)
trap 'rm -rf "${tmp}"' EXIT

fetch() {
	case "${BASE}" in
		http://*|https://*) curl -fsSL -o "${tmp}/$2" "${BASE}/$1" ;;
		*) cp "${BASE}/$1" "${tmp}/$2" ;;
	esac
}

fetch "dists/${SUITE}/InRelease" InRelease
fetch "dists/${SUITE}/Release" Release
fetch "dists/${SUITE}/Release.gpg" Release.gpg
FPR=959EF060D24780D52F7CF61DF6F2F37A1B955730
mkdir -m 0700 "${tmp}/gnupg"
check_sig() {
	gpg --homedir "${tmp}/gnupg" --batch --no-default-keyring \
		--keyring "${KEYRING}" --status-fd 1 --verify "$@" 2>/dev/null \
		| grep -q "^\[GNUPG:\] VALIDSIG ${FPR} " || {
		echo "bad or missing signature: $*" >&2
		exit 1
	}
}
check_sig "${tmp}/InRelease"
check_sig "${tmp}/Release.gpg" "${tmp}/Release"
# InRelease must carry the same Release text that Release.gpg signs.
gpg --homedir "${tmp}/gnupg" --batch --no-default-keyring --keyring "${KEYRING}" \
	--decrypt "${tmp}/InRelease" 2>/dev/null > "${tmp}/Release.inline"
cmp -s "${tmp}/Release.inline" "${tmp}/Release" || { echo "InRelease and Release differ" >&2; exit 1; }
echo "OK signatures (InRelease, Release.gpg) by ${FPR}"

for ARCH in amd64 arm64; do
	fetch "dists/${SUITE}/main/binary-${ARCH}/Packages" "Packages-${ARCH}"
	want=$(awk -v f="main/binary-${ARCH}/Packages" '/^SHA256:/{s=1;next} /^[A-Za-z]/{s=0} s && $3==f{print $1}' "${tmp}/Release")
	got=$(sha256sum "${tmp}/Packages-${ARCH}" | cut -d' ' -f1)
	[ -n "${want}" ] && [ "${want}" = "${got}" ] || { echo "Packages hash mismatch (${ARCH})" >&2; exit 1; }
	echo "OK Packages ${ARCH} ${got}"

	awk '/^Filename:/{f=$2} /^SHA256:/{print $2, f}' "${tmp}/Packages-${ARCH}" | while read -r sum file; do
		fetch "${file}" pkg.deb
		got=$(sha256sum "${tmp}/pkg.deb" | cut -d' ' -f1)
		[ "${sum}" = "${got}" ] || { echo "hash mismatch ${file}" >&2; exit 1; }
		echo "OK ${ARCH} ${file}"
	done
done
