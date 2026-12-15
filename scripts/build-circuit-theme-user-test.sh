#!/bin/bash
# Build the user-level circuit theme test: one script with the theme files inside.
# Usage: scripts/build-circuit-theme-user-test.sh <outdir>
#   -> <outdir>/rc2-circuit-theme-user-test.sh and .sha256
set -eu
ROOT=$(CDPATH='' cd -- "$(dirname "$0")/.." && pwd)
B=${ROOT}/branding/image
out=${1:?usage: build-circuit-theme-user-test.sh <outdir>}
mkdir -p "${out}"
stage=$(mktemp -d); trap 'rm -rf "${stage}"' EXIT
mkdir -p "${stage}/wallpapers" "${stage}/color-schemes"
cp -a "${B}/wallpapers/cyberdeck-circuit" "${stage}/wallpapers/"
cp "${B}/color-schemes/CyberdeckOSLight.colors" "${B}/color-schemes/CyberdeckOSDark.colors" "${stage}/color-schemes/"
cp -a "${B}/look-and-feel/org.cyberdeck.desktop/contents/splash" "${stage}/splash"
cp "${B}/look-and-feel/org.cyberdeck.desktop/metadata.json" "${stage}/lnf-metadata.json"
cp "${ROOT}/firstboot/cyberdeck-theme" "${stage}/cyberdeck-theme"
cp "${ROOT}/scripts/circuit-theme-user-test.sh.in" "${out}/rc2-circuit-theme-user-test.sh"
tar --sort=name --mtime='2026-01-01 00:00Z' --owner=0 --group=0 --numeric-owner -C "${stage}" -czf - . | base64 -w 76 >> "${out}/rc2-circuit-theme-user-test.sh"
chmod 0755 "${out}/rc2-circuit-theme-user-test.sh"
( cd "${out}" && sha256sum rc2-circuit-theme-user-test.sh > rc2-circuit-theme-user-test.sh.sha256 )
bash -n "${out}/rc2-circuit-theme-user-test.sh"
echo "built ${out}/rc2-circuit-theme-user-test.sh"; cat "${out}/rc2-circuit-theme-user-test.sh.sha256"
