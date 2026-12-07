#!/bin/bash
# Build the private Waydroid / GPSBabel / SDRplay Rig test: one script with the files inside.
# Usage: scripts/build-abc-test.sh <outdir> -> <outdir>/rc2-abc-test.sh and .sha256
set -eu
ROOT=$(CDPATH='' cd -- "$(dirname "$0")/.." && pwd)
out=${1:?usage: build-abc-test.sh <outdir>}
mkdir -p "${out}"
stage=$(mktemp -d); trap 'rm -rf "${stage}"' EXIT
cp "${ROOT}/firstboot/cyberdeck-waydroid" "${ROOT}/firstboot/cyberdeck-sdrplay" \
	"${ROOT}/firstboot/cyberdeck-sdrplay-setup" "${ROOT}/firstboot/cyberdeck-sdrplay.desktop" \
	"${ROOT}/control-panel/cyberdeck-control-panel" "${ROOT}/firstboot/cyberdeck-extras-gui" "${ROOT}/firstboot/cyberdeck-catalog.sh" "${ROOT}/firstboot/cyberdeck-extras-recipes.sh" "${stage}/"
cp "${ROOT}/scripts/abc-test.sh.in" "${out}/rc2-abc-test.sh"
tar --sort=name --mtime='2026-01-01 00:00Z' --owner=0 --group=0 --numeric-owner -C "${stage}" -czf - . | base64 -w 76 >> "${out}/rc2-abc-test.sh"
chmod 0755 "${out}/rc2-abc-test.sh"
( cd "${out}" && sha256sum rc2-abc-test.sh > rc2-abc-test.sh.sha256 )
bash -n "${out}/rc2-abc-test.sh"
echo "built ${out}/rc2-abc-test.sh"; cat "${out}/rc2-abc-test.sh.sha256"
