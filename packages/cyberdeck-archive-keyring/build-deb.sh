#!/bin/sh
# Build cyberdeck-archive-keyring (2026.12.29) for amd64 and arm64:
# public signing key, deb822 apt source, 2.0 hotfixes, and the Cyberdeck OS 2.0.2 update
# (Chrome Flatpak fix, Docker LAN firewall fix, Pi 5 ARM64 Install Extras + pkexec,
# patched Update Manager with Cyberdeck Password Manager 1.0.0, and Why It's Free UI).
set -eu
ROOT="$(CDPATH='' cd -- "$(dirname "$0")" && pwd)"
REPO="$(CDPATH='' cd -- "${ROOT}/../.." && pwd)"
VER=2026.12.29
NAME=cyberdeck-archive-keyring
OUT="${1:-${ROOT}}"
mkdir -p "${OUT}"

expect=959EF060D24780D52F7CF61DF6F2F37A1B955730
got=$(gpg --show-keys --with-colons "${ROOT}/cyberdeck-archive-keyring.gpg" | awk -F: '/^pub:/{keys++} /^fpr:/ && !seen {first=$10; seen=1} END {if (keys==1) print first}')
if [ "${got}" != "${expect}" ]; then
  echo "archive keyring must contain exactly one key, fingerprint ${expect} (got ${got:-none})" >&2
  exit 1
fi

build_arch() {
  ARCH="$1"
  stage=$(mktemp -d)
  chmod 0755 "${stage}"
  mkdir -p "${stage}/DEBIAN" "${stage}/usr/share/keyrings" "${stage}/etc/apt/sources.list.d" "${stage}/etc/apt/preferences.d" "${stage}/usr/share/doc/${NAME}" "${stage}/usr/share/cyberdeck/updates/2.0-fixes" "${stage}/usr/lib/cyberdeck"
  install -m 0644 "${ROOT}/cyberdeck-archive-keyring.gpg" "${stage}/usr/share/keyrings/cyberdeck-archive-keyring.gpg"
  install -m 0644 "${ROOT}/cyberdeck.sources" "${stage}/etc/apt/sources.list.d/cyberdeck.sources"
  install -m 0644 "${ROOT}/cyberdeck-archive.pref" "${stage}/etc/apt/preferences.d/cyberdeck-archive.pref"
  install -m 0644 "${ROOT}/README.md" "${stage}/usr/share/doc/${NAME}/README.md"
  install -m 0755 "${REPO}/firstboot/cyberdeck-conky-sensors" "${stage}/usr/share/cyberdeck/updates/2.0-fixes/cyberdeck-conky-sensors"
  install -m 0755 "${REPO}/firstboot/cyberdeck-theme" "${stage}/usr/share/cyberdeck/updates/2.0-fixes/cyberdeck-theme"
  install -m 0644 "${REPO}/branding/image/look-and-feel/org.cyberdeck.desktop/contents/defaults" "${stage}/usr/share/cyberdeck/updates/2.0-fixes/defaults"
  cp -a "${ROOT}/updates-202" "${stage}/usr/lib/cyberdeck/updates-202"
  chmod 0755 "${stage}/usr/lib/cyberdeck/updates-202/apply-202-update.py"
  cat > "${stage}/usr/share/doc/${NAME}/copyright" <<'COPY'
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: cyberdeck-archive-keyring
Files: *
Copyright: 2026 Cyberdeck OS maintainers
License: GPL-3
COPY
  printf '%s\n' /etc/apt/sources.list.d/cyberdeck.sources /etc/apt/preferences.d/cyberdeck-archive.pref > "${stage}/DEBIAN/conffiles"
  cat > "${stage}/DEBIAN/postinst" <<'POST'
#!/bin/sh
set -e
FIXDIR="/usr/share/cyberdeck/updates/2.0-fixes"
if [ "$1" = "configure" ] && [ -d "${FIXDIR}" ]; then
  [ -f "${FIXDIR}/cyberdeck-conky-sensors" ] && install -m 0755 -o root -g root "${FIXDIR}/cyberdeck-conky-sensors" /usr/bin/cyberdeck-conky-sensors
  [ -f "${FIXDIR}/cyberdeck-theme" ] && install -m 0755 -o root -g root "${FIXDIR}/cyberdeck-theme" /usr/bin/cyberdeck-theme
  [ -f "${FIXDIR}/defaults" ] && [ -d /usr/share/plasma/look-and-feel/org.cyberdeck.desktop/contents ] && install -m 0644 -o root -g root "${FIXDIR}/defaults" /usr/share/plasma/look-and-feel/org.cyberdeck.desktop/contents/defaults
  for catfile in /usr/share/cyberdeck/extras-catalog.txt /usr/share/cyberdeck/branding/extras-catalog.txt; do
    [ -f "${catfile}" ] && grep -q 'libgl1-mesa-dri nvidia-detect' "${catfile}" && sed -i 's/libgl1-mesa-dri nvidia-detect/libgl1-mesa-dri/g' "${catfile}"
  done
fi
if [ "$1" = "configure" ] && [ -x /usr/lib/cyberdeck/updates-202/apply-202-update.py ]; then
  /usr/lib/cyberdeck/updates-202/apply-202-update.py || true
fi
exit 0
POST
  chmod 0755 "${stage}/DEBIAN/postinst"
  printf "#!/bin/sh\nset -e\nexit 0\n" > "${stage}/DEBIAN/postrm"
  chmod 0755 "${stage}/DEBIAN/postrm"
  DEPENDS_LINE=""
  if [ "${ARCH}" = "arm64" ]; then DEPENDS_LINE="Depends: pkexec"; fi
  cat > "${stage}/DEBIAN/control" <<CTRL
Package: ${NAME}
Version: ${VER}
Section: misc
Priority: optional
Architecture: ${ARCH}
${DEPENDS_LINE}
Maintainer: Cyberdeck OS <cyberdeck-os@users.noreply.github.com>
Description: Signing key, apt source, and Cyberdeck OS 2.0.2 update
 Installs the public key that signs https://venuspcs.github.io/cyberdeck-os/apt
 and a deb822 source file that points apt at it, plus the Cyberdeck OS 2.0.2
 update (Flatpak Chrome fix, Docker LAN firewall fix, Pi 5 ARM64 Install
 Extras + pkexec, Update Manager with Cyberdeck Password Manager 1.0.0, and
 Why It's Free UI). Key fingerprint:
 959E F060 D247 80D5 2F7C  F61D F6F2 F37A 1B95 5730
CTRL
  sed -i '/^$/d' "${stage}/DEBIAN/control"
  deb="${OUT}/${NAME}_${VER}_${ARCH}.deb"
  dpkg-deb --root-owner-group --build "${stage}" "${deb}" >/dev/null
  echo "built ${deb}"
  rm -rf "${stage}"
}

build_arch amd64
build_arch arm64
