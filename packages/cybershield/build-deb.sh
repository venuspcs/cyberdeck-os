#!/bin/sh
# Build the cybershield package: delivers CyberShield 1.4.1 (system Flatpak) to Cyberdeck OS 2.0
# through the signed Cyberdeck apt repository, and applies the AppArmor freshclam.conf fix.
# Architecture-specific (amd64 / arm64): each .deb carries the matching CyberShield Flatpak bundle,
# checked against the SHA-256 published in the venuspcs/cybershield v1.4.1 release.
#
#   packages/cybershield/build-deb.sh OUTDIR [amd64|arm64] [BUNDLE_DIR]
#
# BUNDLE_DIR (optional) holds already-downloaded bundles; otherwise they are downloaded from GitHub.
set -eu
ROOT="$(CDPATH='' cd -- "$(dirname "$0")" && pwd)"
OUT="${1:?usage: build-deb.sh OUTDIR [amd64|arm64] [BUNDLE_DIR]}"
ONLY="${2:-}"
BUNDLES="${3:-}"
VER=1.4.1
NAME=cybershield
BASE="https://github.com/venuspcs/cybershield/releases/download/v${VER}"
mkdir -p "${OUT}"
cache=$(mktemp -d)
trap 'rm -rf "${cache}"' EXIT

sha_for() {
	case "$1" in
		x86_64) echo 76058c5aba220888f0947837693f559ece87b6019dcce037bba995559e6d335b ;;
		aarch64) echo f54dff214cd7346564d27a73268deeaf7ce6ea0905bc83ba9d2c50db6f07cd40 ;;
	esac
}

for debarch in amd64 arm64; do
	[ -z "${ONLY}" ] || [ "${ONLY}" = "${debarch}" ] || continue
	case "${debarch}" in
		amd64) fa=x86_64 ;;
		arm64) fa=aarch64 ;;
	esac
	bundle="CyberShield-${VER}-${fa}.flatpak"
	if [ -n "${BUNDLES}" ] && [ -f "${BUNDLES}/${bundle}" ]; then
		cp "${BUNDLES}/${bundle}" "${cache}/${bundle}"
	else
		curl -fsSL -o "${cache}/${bundle}" "${BASE}/${bundle}"
	fi
	got=$(sha256sum "${cache}/${bundle}" | cut -d' ' -f1)
	if [ "${got}" != "$(sha_for "${fa}")" ]; then
		echo "SHA-256 mismatch for ${bundle}: ${got}" >&2
		exit 1
	fi

	stage=$(mktemp -d); chmod 0755 "$stage"
	mkdir -p "${stage}/DEBIAN" "${stage}/usr/share/cybershield" "${stage}/usr/share/doc/${NAME}"
	install -m 0644 "${cache}/${bundle}" "${stage}/usr/share/cybershield/${bundle}"
	install -m 0755 "${ROOT}/cybershield-apt-update" "${stage}/usr/share/cybershield/cybershield-apt-update"
	cat > "${stage}/usr/share/doc/${NAME}/copyright" <<'COPY'
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: CyberShield
Source: https://github.com/venuspcs/cybershield
Files: *
Copyright: 2026 Richard Colbert (Veteran Prepper)
License: GPL-3+
 On Debian systems, the complete text of the GNU General Public
 License version 3 can be found in /usr/share/common-licenses/GPL-3.
COPY
	installed=$(du -k -s "${stage}/usr" | cut -f1)
	cat > "${stage}/DEBIAN/control" <<CTRL
Package: ${NAME}
Version: ${VER}
Section: utils
Priority: optional
Architecture: ${debarch}
Installed-Size: ${installed}
Depends: flatpak
Maintainer: Cyberdeck OS <cyberdeck-os@users.noreply.github.com>
Homepage: https://github.com/venuspcs/cybershield
Description: CyberShield ${VER} security suite update for Cyberdeck OS
 Installs CyberShield ${VER} as a system-wide Flatpak (io.github.venuspcs.CyberShield)
 and allows virus-definition updates under AppArmor on Debian 13 by adding the
 read-only rule for /etc/cybershield/freshclam.conf to the freshclam profile.
 CyberShield ${VER} fixes freshclam under AppArmor, reports fail2ban truthfully
 when it fails to start, follows the system Light or Dark theme, and opens
 About/Donate only on the first run.
CTRL
	cat > "${stage}/DEBIAN/postinst" <<'POST'
#!/bin/sh
set -e
case "$1" in
	configure)
		if [ -x /usr/share/cybershield/cybershield-apt-update ]; then
			/usr/share/cybershield/cybershield-apt-update || echo "cybershield: update step reported a problem (see above); it will be retried on the next upgrade or reinstall" >&2
		fi
		;;
esac
exit 0
POST
	chmod 0755 "${stage}/DEBIAN/postinst"
	deb="${OUT}/${NAME}_${VER}_${debarch}.deb"
	dpkg-deb --root-owner-group -Zxz --build "${stage}" "${deb}" >/dev/null
	rm -rf "${stage}"
	echo "built ${deb}"
done
