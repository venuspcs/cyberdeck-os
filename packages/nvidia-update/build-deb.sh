#!/bin/sh
# Build the updater .deb and a tarball. Does not install a driver.
set -eu
ROOT="$(CDPATH='' cd -- "$(dirname "$0")" && pwd)"
REPO="$(CDPATH='' cd -- "${ROOT}/../.." && pwd)"
VER=1.0.0
NAME=cyberdeck-nvidia-update
OUT="${1:-${REPO}/build/nvidia-update}"
rm -rf "${OUT}"
mkdir -p "${OUT}/stage/DEBIAN" \
	"${OUT}/stage/usr/sbin" \
	"${OUT}/stage/usr/bin" \
	"${OUT}/stage/usr/lib/cyberdeck" \
	"${OUT}/stage/usr/share/cyberdeck" \
	"${OUT}/stage/usr/share/doc/${NAME}" \
	"${OUT}/stage/usr/share/initramfs-tools/hooks" \
	"${OUT}/tar"

install -m 0755 "${ROOT}/cyberdeck-nvidia-update" "${OUT}/stage/usr/sbin/cyberdeck-nvidia-update"
install -m 0755 "${ROOT}/cyberdeck-nvidia-rollback" "${OUT}/stage/usr/sbin/cyberdeck-nvidia-rollback"
install -m 0755 "${ROOT}/cyberdeck-display-scale" "${OUT}/stage/usr/bin/cyberdeck-display-scale"
install -m 0755 "${ROOT}/lib.sh" "${OUT}/stage/usr/lib/cyberdeck/nvidia-update.sh"
install -m 0644 "${ROOT}/nvidia-driver.env" "${OUT}/stage/usr/lib/cyberdeck/nvidia-driver.env"
install -m 0644 "${ROOT}/cuda-archive-keyring.gpg" "${OUT}/stage/usr/share/cyberdeck/cuda-archive-keyring.gpg"
install -m 0755 "${REPO}/firstboot/cyberdeck-gpu" "${OUT}/stage/usr/lib/cyberdeck/cyberdeck-gpu.new"
install -m 0755 "${REPO}/firstboot/cyberdeck-theme" "${OUT}/stage/usr/bin/cyberdeck-theme"
install -m 0755 "${REPO}/firstboot/cyberdeck-theme" "${OUT}/stage/usr/lib/cyberdeck/cyberdeck-theme.new"
install -m 0755 "${REPO}/firstboot/cyberdeck-gpu-decide.sh" "${OUT}/stage/usr/lib/cyberdeck/cyberdeck-gpu-decide.sh"
install -m 0755 "${REPO}/installer/initramfs-hook-zz-cyberdeck-nvidia-omit" \
	"${OUT}/stage/usr/share/initramfs-tools/hooks/zz-cyberdeck-nvidia-omit"
install -m 0644 "${ROOT}/README.md" "${OUT}/stage/usr/share/doc/${NAME}/README.md"
cat > "${OUT}/stage/DEBIAN/control" <<EOF
Package: ${NAME}
Version: ${VER}
Section: utils
Priority: optional
Architecture: all
Maintainer: Cyberdeck OS <cyberdeck-os@users.noreply.github.com>
Depends: pciutils, mokutil, openssl, initramfs-tools, kscreen
Description: In-place NVIDIA driver update for an installed Cyberdeck OS
 Installs the pinned open 595 driver from NVIDIA's Debian 13 CUDA
 repository. Does not switch the desktop session until reboot.
 Reboot is required. This package has not been tested on hardware.
EOF

deb="${OUT}/${NAME}_${VER}_all.deb"
dpkg-deb --root-owner-group --build "${OUT}/stage" "${deb}"

# Tarball with the same payload plus an install script. No DEBIAN metadata.
cp -a "${OUT}/stage/usr" "${OUT}/tar/usr"
cat > "${OUT}/tar/install.sh" <<'EOF'
#!/bin/sh
# Copy the updater onto this machine. Does not change the driver.
# sudo asks for your password. This does not install passwordless sudo.
set -eu
if [ "$(id -u)" -ne 0 ]; then
	echo "Run: sudo ./install.sh" >&2
	echo "sudo asks for your password. This does not install passwordless sudo." >&2
	exit 1
fi
here=$(CDPATH='' cd -- "$(dirname "$0")" && pwd)
mkdir -p /usr/sbin /usr/bin /usr/lib/cyberdeck /usr/share/cyberdeck /usr/share/initramfs-tools/hooks /usr/share/doc/cyberdeck-nvidia-update
cp -a "${here}/usr/sbin/." /usr/sbin/
cp -a "${here}/usr/bin/." /usr/bin/
cp -a "${here}/usr/lib/cyberdeck/." /usr/lib/cyberdeck/
cp -a "${here}/usr/share/cyberdeck/." /usr/share/cyberdeck/
cp -a "${here}/usr/share/initramfs-tools/hooks/." /usr/share/initramfs-tools/hooks/
cp -a "${here}/usr/share/doc/cyberdeck-nvidia-update/." /usr/share/doc/cyberdeck-nvidia-update/
echo "Installed. The driver was not changed."
echo "Next: sudo cyberdeck-nvidia-update"
echo "Then reboot. Rollback later with: sudo cyberdeck-nvidia-rollback"
EOF
chmod 0755 "${OUT}/tar/install.sh"
# The doc path is created by cp of usr, but the install script also copies doc from the tar root.
mkdir -p "${OUT}/tar/usr/share/doc/cyberdeck-nvidia-update"
cp -a "${OUT}/stage/usr/share/doc/cyberdeck-nvidia-update/." "${OUT}/tar/usr/share/doc/cyberdeck-nvidia-update/"
tar="${OUT}/${NAME}-${VER}.tar.gz"
tar -C "${OUT}/tar" -czf "${tar}" install.sh usr
(
	cd "${OUT}"
	sha256sum "$(basename "${deb}")" "$(basename "${tar}")" > SHA256SUMS
)
echo "Wrote ${deb}"
echo "Wrote ${tar}"
cat "${OUT}/SHA256SUMS"
