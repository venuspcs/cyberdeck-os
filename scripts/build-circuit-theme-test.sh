#!/bin/bash
# Build the circuit theme test: one script with the theme files inside.
# Usage: scripts/build-circuit-theme-test.sh <outdir> -> <outdir>/rc2-circuit-theme-test.sh and .sha256
set -eu
ROOT=$(CDPATH='' cd -- "$(dirname "$0")/.." && pwd)
B=${ROOT}/branding/image
out=${1:?usage: build-circuit-theme-test.sh <outdir>}
mkdir -p "${out}"
stage=$(mktemp -d); trap 'rm -rf "${stage}"' EXIT
mkdir -p "${stage}/wallpapers" "${stage}/color-schemes" "${stage}/bin" "${stage}/grub" "${stage}/plymouth"
cp -a "${B}/wallpapers/cyberdeck-circuit" "${stage}/wallpapers/"
cp "${B}/color-schemes/CyberdeckOSLight.colors" "${B}/color-schemes/CyberdeckOSDark.colors" "${stage}/color-schemes/"
cp "${ROOT}/firstboot/cyberdeck-theme" "${stage}/bin/cyberdeck-theme"
cp "${B}/grub/theme.txt" "${B}/grub/background.png" "${B}"/grub/menu_*.png "${B}"/grub/select_*.png "${stage}/grub/"
cp "${B}/plymouth/cyberdeck.script" "${B}/plymouth/cyberdeck.plymouth" "${B}/plymouth/background.png" "${stage}/plymouth/"
cp "${B}/logo.png" "${stage}/plymouth/logo.png"
cp -a "${B}/look-and-feel/org.cyberdeck.desktop/contents/splash" "${stage}/splash"
cp "${B}/look-and-feel/org.cyberdeck.desktop/contents/defaults" "${stage}/look-and-feel-defaults"
cp "${ROOT}/scripts/circuit-theme-test.sh.in" "${out}/rc2-circuit-theme-test.sh"
tar --sort=name --mtime='2026-01-01 00:00Z' --owner=0 --group=0 --numeric-owner -C "${stage}" -czf - . | base64 -w 76 >> "${out}/rc2-circuit-theme-test.sh"
chmod 0755 "${out}/rc2-circuit-theme-test.sh"
( cd "${out}" && sha256sum rc2-circuit-theme-test.sh > rc2-circuit-theme-test.sh.sha256 )
bash -n "${out}/rc2-circuit-theme-test.sh"
echo "built ${out}/rc2-circuit-theme-test.sh"; cat "${out}/rc2-circuit-theme-test.sh.sha256"
