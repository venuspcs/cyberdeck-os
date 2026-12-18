#!/bin/sh
# Build cyberdeck-archive-keyring: the public signing key, the deb822
# source for the Cyberdeck OS apt repository, and Cyberdeck OS 2.0 hotfixes
# (Conky GPU sensor fallback, Plasma panel day/night theme sync, and safe
# graphics-drivers catalog without nvidia-detect conflict).
# No private key is used here.
set -eu
ROOT="$(CDPATH='' cd -- "$(dirname "$0")" && pwd)"
REPO="$(CDPATH='' cd -- "${ROOT}/../.." && pwd)"
VER=2026.12.18
NAME=cyberdeck-archive-keyring
OUT="${1:-${ROOT}}"
stage=$(mktemp -d)
chmod 0755 "${stage}"
trap 'rm -rf "${stage}"' EXIT
mkdir -p "${stage}/DEBIAN" \
	"${stage}/usr/share/keyrings" \
	"${stage}/etc/apt/sources.list.d" \
	"${stage}/etc/apt/preferences.d" \
	"${stage}/usr/share/doc/${NAME}" \
	"${stage}/usr/share/cyberdeck/updates/2.0-fixes" \
	"${OUT}"
install -m 0644 "${ROOT}/cyberdeck-archive-keyring.gpg" \
	"${stage}/usr/share/keyrings/cyberdeck-archive-keyring.gpg"
install -m 0644 "${ROOT}/cyberdeck.sources" \
	"${stage}/etc/apt/sources.list.d/cyberdeck.sources"
install -m 0644 "${ROOT}/cyberdeck-archive.pref" \
	"${stage}/etc/apt/preferences.d/cyberdeck-archive.pref"
install -m 0644 "${ROOT}/README.md" "${stage}/usr/share/doc/${NAME}/README.md"
install -m 0755 "${REPO}/firstboot/cyberdeck-conky-sensors" \
	"${stage}/usr/share/cyberdeck/updates/2.0-fixes/cyberdeck-conky-sensors"
install -m 0755 "${REPO}/firstboot/cyberdeck-theme" \
	"${stage}/usr/share/cyberdeck/updates/2.0-fixes/cyberdeck-theme"
install -m 0644 "${REPO}/branding/image/look-and-feel/org.cyberdeck.desktop/contents/defaults" \
	"${stage}/usr/share/cyberdeck/updates/2.0-fixes/defaults"
cat > "${stage}/usr/share/doc/${NAME}/copyright" <<'COPY'
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: cyberdeck-archive-keyring
Files: *
Copyright: 2026 Cyberdeck OS maintainers
License: GPL-3
 On Debian systems, the complete text of the GNU General Public
 License version 3 can be found in /usr/share/common-licenses/GPL-3.
 The key file is public data for the Cyberdeck OS apt repository.
COPY
expect=959EF060D24780D52F7CF61DF6F2F37A1B955730
got=$(gpg --show-keys --with-colons "${stage}/usr/share/keyrings/cyberdeck-archive-keyring.gpg" \
	| awk -F: '/^pub:/{keys++} /^fpr:/ && !seen {first=$10; seen=1} END {if (keys==1) print first}')
if [ "${got}" != "${expect}" ]; then
	echo "archive keyring must contain exactly one key, fingerprint ${expect} (got ${got:-none})" >&2
	exit 1
fi
printf '%s\n' /etc/apt/sources.list.d/cyberdeck.sources \
	/etc/apt/preferences.d/cyberdeck-archive.pref > "${stage}/DEBIAN/conffiles"
cat > "${stage}/DEBIAN/postinst" <<'POST'
#!/bin/sh
set -e
FIXDIR="/usr/share/cyberdeck/updates/2.0-fixes"
if [ "$1" = "configure" ] && [ -d "${FIXDIR}" ]; then
	if [ -f "${FIXDIR}/cyberdeck-conky-sensors" ]; then
		install -m 0755 -o root -g root "${FIXDIR}/cyberdeck-conky-sensors" /usr/bin/cyberdeck-conky-sensors
	fi
	if [ -f "${FIXDIR}/cyberdeck-theme" ]; then
		install -m 0755 -o root -g root "${FIXDIR}/cyberdeck-theme" /usr/bin/cyberdeck-theme
	fi
	if [ -f "${FIXDIR}/defaults" ] && [ -d /usr/share/plasma/look-and-feel/org.cyberdeck.desktop/contents ]; then
		install -m 0644 -o root -g root "${FIXDIR}/defaults" /usr/share/plasma/look-and-feel/org.cyberdeck.desktop/contents/defaults
	fi
	for catfile in /usr/share/cyberdeck/extras-catalog.txt /usr/share/cyberdeck/branding/extras-catalog.txt; do
		if [ -f "${catfile}" ] && grep -q 'libgl1-mesa-dri nvidia-detect' "${catfile}"; then
			sed -i 's/libgl1-mesa-dri nvidia-detect/libgl1-mesa-dri/g' "${catfile}"
		fi
	done
fi
exit 0
POST
chmod 0755 "${stage}/DEBIAN/postinst"
cat > "${stage}/DEBIAN/control" <<CTRL
Package: ${NAME}
Version: ${VER}
Section: misc
Priority: optional
Architecture: all
Maintainer: Cyberdeck OS <cyberdeck-os@users.noreply.github.com>
Description: Signing key, apt source, and Cyberdeck OS 2.0 stability fixes
 Installs the public key that signs https://venuspcs.github.io/cyberdeck-os/apt
 and a deb822 source file that points apt at it, plus Cyberdeck OS 2.0 fixes
 for Conky GPU sensors, KDE Plasma panel day/night theme syncing, and the
 graphics-drivers extras catalog entry. Key fingerprint:
 959E F060 D247 80D5 2F7C  F61D F6F2 F37A 1B95 5730
CTRL
deb="${OUT}/${NAME}_${VER}_all.deb"
dpkg-deb --root-owner-group --build "${stage}" "${deb}" >/dev/null
echo "built ${deb}"
