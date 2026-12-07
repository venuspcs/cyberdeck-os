#!/bin/bash
# Build the private night-vision Rig test: one script with the files inside.
# Usage: scripts/build-nightvision-test.sh <outdir> -> <outdir>/rc2-nightvision-test.sh and .sha256
set -eu
ROOT=$(CDPATH='' cd -- "$(dirname "$0")/.." && pwd)
out=${1:?usage: build-nightvision-test.sh <outdir>}
mkdir -p "${out}"
stage=$(mktemp -d); trap 'rm -rf "${stage}"' EXIT
cp "${ROOT}/firstboot/cyberdeck-nightvision" "${ROOT}/control-panel/cyberdeck-nightvision-tray" \
	"${ROOT}/control-panel/cyberdeck-control-panel" "${ROOT}/firstboot/cyberdeck-nightvision.desktop" \
	"${ROOT}/firstboot/cyberdeck-nightvision-tray.desktop" \
	"${ROOT}/branding/image/color-schemes/CyberdeckNightVision.colors" "${stage}/"
cp "${ROOT}/scripts/nightvision-test.sh.in" "${out}/rc2-nightvision-test.sh"
tar --sort=name --mtime='2026-01-01 00:00Z' --owner=0 --group=0 --numeric-owner -C "${stage}" -czf - . | base64 -w 76 >> "${out}/rc2-nightvision-test.sh"
chmod 0755 "${out}/rc2-nightvision-test.sh"
( cd "${out}" && sha256sum rc2-nightvision-test.sh > rc2-nightvision-test.sh.sha256 )
bash -n "${out}/rc2-nightvision-test.sh"
echo "built ${out}/rc2-nightvision-test.sh"; cat "${out}/rc2-nightvision-test.sh.sha256"
