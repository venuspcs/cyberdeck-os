#!/bin/sh
set -eu
OUT="${1:?usage: build-deb.sh OUTDIR}"
VER=1.1.0
DEB="cyberdeck-app-store_${VER}_all.deb"
URL="https://github.com/venuspcs/cyberdeck-app-store/releases/download/v${VER}/${DEB}"
WANT="4c08171af723ca1a6ab2bb4f9d564e905d14717767336f73ce1131e491baa302"
mkdir -p "${OUT}"
curl -fsSL --retry 3 -o "${OUT}/${DEB}" "${URL}"
GOT=$(sha256sum "${OUT}/${DEB}" | cut -d" " -f1)
[ "${GOT}" = "${WANT}" ] || { echo "SHA-256 mismatch: ${GOT}" >&2; exit 1; }
echo "checked ${DEB}"
