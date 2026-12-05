#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
OUT="${1:-${root}}"
stage=$(mktemp -d)
mkdir -p "${OUT}"
mkdir -p "${stage}/usr/bin" "${stage}/DEBIAN"
cp "${root}/cyberdeck-nas" "${stage}/usr/bin/cyberdeck-nas"
chmod 0755 "${stage}/usr/bin/cyberdeck-nas"
cp "${root}/debian/control" "${stage}/DEBIAN/control"
dpkg-deb --root-owner-group --build "${stage}" "${OUT}/cyberdeck-nas_0.1.0_all.deb"
echo "built ${OUT}/cyberdeck-nas_0.1.0_all.deb"
