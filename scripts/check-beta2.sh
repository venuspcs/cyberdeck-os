#!/bin/sh
# Static checks for the Beta 2 image tree. Does not build an ISO.
set -eu
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
fail=0
check() {
	if ! grep -F -q "$2" "$1"; then
		echo "missing in $1: $2" >&2
		fail=1
	fi
}
check "$ROOT/branding/image/os-release" "Cyberdeck OS Release Candidate 1"
check "$ROOT/branding/image/issue" "Cyberdeck OS Release Candidate 1"
check "$ROOT/branding/image/plymouth/cyberdeck.script" "SetDisplayPasswordFunction"
if grep -q 'password cyberdeck' "$ROOT/branding/image/issue" "$ROOT/branding/image/issue.net" "$ROOT/branding/image/motd"; then
	echo "installed banner still mentions the live password" >&2
	fail=1
fi
if grep -q 'GRUB_DEFAULT=' "$ROOT/firstboot/cyberdeck-gpu"; then
	echo "cyberdeck-gpu still overrides GRUB_DEFAULT" >&2
	fail=1
fi
check "$ROOT/branding/image/grub-cyberdeck.cfg" "GRUB_DEFAULT=0"
check "$ROOT/branding/image/xorg-nvidia.conf" "MatchDriver \"nvidia-drm\""
check "$ROOT/branding/image/xorg-nvidia.conf" "PrimaryGPU"
check "$ROOT/branding/image/xorg-nvidia.conf" "Driver \"nvidia\""
check "$ROOT/firstboot/cyberdeck-gpu" "10-nvidia.conf"
check "$ROOT/firstboot/cyberdeck-gpu" "BusID"
if [ -e "$ROOT/installer/initramfs-hook-cyberdeck-nvidia" ]; then
	echo "cyberdeck-nvidia initramfs hook should be deleted" >&2
	fail=1
fi
check "$ROOT/branding/image/grub-cyberdeck.cfg" "nvidia-drm.modeset=1"
check "$ROOT/installer/cyberdeck-installed-fix" "splash"
check "$ROOT/installer/cyberdeck-installed-fix" "/usr/share/xsessions/plasmax11.desktop"
check "$ROOT/installer/cyberdeck-nvidia-xorg" "update-alternatives --auto glx"
check "$ROOT/installer/cyberdeck-nvidia-xorg" "xserver-xorg-video-nvidia"
check "$ROOT/firstboot/cyberdeck-gpu" "DisplayServer"
check "$ROOT/installer/cyberdeck-installed-fix" "GRUB_CMDLINE_LINUX_DEFAULT"
check "$ROOT/installer/cyberdeck-installed-fix" "6.12"
check "$ROOT/installer/calamares/modules/partition.conf" "noEncrypt: true"
check "$ROOT/installer/calamares/modules/finished.conf" "Remove the USB drive, then restart"
check "$ROOT/branding/image/mimeapps.list" "text/plain=org.kde.kate.desktop"
check "$ROOT/branding/image/mimeapps.list" "text/markdown=org.kde.kate.desktop"
check "$ROOT/branding/image/mimeapps.list" "application/json=org.kde.kate.desktop"
check "$ROOT/packages/amd64/ci.list.chroot" "kate"
check "$ROOT/packages/amd64/lite.list.chroot" "kate"
check "$ROOT/packages/amd64/ci.list.chroot" "notepadqq"
check "$ROOT/firstboot/cyberdeck-gpu" "modeset=1 fbdev=1"
check "$ROOT/branding/image/mimeapps.list" "application/pdf=okularApplication_pdf.desktop"
check "$ROOT/branding/image/mimeapps.list" "application/vnd.oasis.opendocument.text=libreoffice-writer.desktop"
check "$ROOT/branding/image/mimeapps.list" "image/jpeg=org.kde.gwenview.desktop"
check "$ROOT/branding/image/mimeapps.list" "audio/mpeg=vlc.desktop"
check "$ROOT/branding/image/mimeapps.list" "video/mp4=vlc.desktop"
check "$ROOT/branding/image/mimeapps.list" "application/zip=org.kde.ark.desktop"
check "$ROOT/branding/image/mimeapps.list" "x-scheme-handler/https=brave-browser.desktop"
check "$ROOT/packages/amd64/ci.list.chroot" "kwin-x11"
check "$ROOT/packages/amd64/ci.list.chroot" "firmware-amd-graphics"
check "$ROOT/packages/amd64/ci.list.chroot" "intel-media-va-driver"
check "$ROOT/branding/image/cyberdeck-hardware.pref" "linux-headers-"
check "$ROOT/firstboot/cyberdeck-gpu" "plasmax11"
check "$ROOT/firstboot/cyberdeck-gpu" "modeset=1 fbdev=1"
check "$ROOT/firstboot/cyberdeck-gpu" "NVreg_PreserveVideoMemoryAllocations=1"
check "$ROOT/firstboot/cyberdeck-gpu" "nvidia-suspend.service"
check "$ROOT/firstboot/cyberdeck-gpu-decide.sh" "565"
check "$ROOT/installer/cyberdeck-apply-image" "libnvidia-egl-wayland1"
check "$ROOT/packages/nvidia-update/lib.sh" "libnvidia-allocator1"
check "$ROOT/packages/nvidia-update/lib.sh" "nvidia-driver-pinning-595"
check "$ROOT/installer/cyberdeck-nvidia-install" "cyberdeck_nv_apt_install"
check "$ROOT/packages/nvidia-update/lib.sh" "nvidia-kernel-open-dkms"
check "$ROOT/packages/nvidia-update/nvidia-driver.env" "595.112.13"
check "$ROOT/packages/nvidia-update/lib.sh" "cyberdeck_nv_packages"
check "$ROOT/installer/cyberdeck-apply-image" "nvidia-drm_gbm.so"
check "$ROOT/branding/image/cyberdeck-blacklist-nouveau.conf" "blacklist nouveau"
check "$ROOT/branding/image/cyberdeck-blacklist-nouveau.conf" "options nouveau modeset=0"
check "$ROOT/build/amd64/config/hooks/normal/0800-cyberdeck-bootmenu.hook.binary" "modprobe.blacklist=nouveau rd.driver.blacklist=nouveau"
check "$ROOT/build/amd64/config/hooks/normal/0800-cyberdeck-bootmenu.hook.binary" "Safe graphics"
check "$ROOT/firstboot/cyberdeck-gpu" "blacklist nouveau"
if grep -q 'rm -f /etc/modprobe.d/blacklist-nouveau.conf' "$ROOT/firstboot/cyberdeck-gpu"; then
	echo "cyberdeck-gpu still removes the nouveau blacklist" >&2
	fail=1
fi
check "$ROOT/build/amd64/config/hooks/normal/0800-cyberdeck-bootmenu.hook.binary" "efi_gop"
check "$ROOT/docs/ROADMAP.md" "Pi V3D"
check "$ROOT/docs/ROADMAP.md" "Panfrost"
if grep -q 'meshcore-web:latest' "$ROOT/firstboot/nomad-supply.yml.in"; then
	echo "meshcore image is back in the supply file" >&2
	fail=1
fi
if grep -q '^deb ' "$ROOT/branding/image/debian.sources"; then
	echo "debian.sources still has a one-line deb entry" >&2
	fail=1
fi
# The 1 MiB BIOS gap must be the entry that carries noEncrypt, not only /boot.
python3 - << PY
from pathlib import Path
text = Path("$ROOT/installer/calamares/modules/partition.conf").read_text()
bios = text.split('name: "biosboot"', 1)[1].split('name: "boot"', 1)[0]
if "noEncrypt: true" not in bios:
    raise SystemExit("biosboot entry is not noEncrypt")
print("biosboot noEncrypt ok")
PY
check "$ROOT/firstboot/cyberdeck-apt-source.sh" "cyberdeck_ensure_apt_source"
check "$ROOT/firstboot/cyberdeck-apt-source.sh" "brave-browser-archive-keyring.gpg"
check "$ROOT/firstboot/cyberdeck-extras" "apt-get update failed"
check "$ROOT/firstboot/cyberdeck-extras" "/opt/Grok Bot/chrome-sandbox"
check "$ROOT/firstboot/cyberdeck-extras" "chmod 4755"
check "$ROOT/firstboot/cyberdeck-extras" "appimage.bak"
check "$ROOT/scripts/fetch-aime-flatpak.sh" "isLatest"
check "$ROOT/.github/workflows/build-amd64.yml" "fetch-aime-flatpak.sh"
check "$ROOT/installer/cyberdeck-apply-image" "flatpak install -y --system"
check "$ROOT/installer/cyberdeck-apply-image" "io.github.venuspcs.AIME"
check "$ROOT/branding/image/kwinrc" "aime-hotkey-talkEnabled=true"
check "$ROOT/branding/image/kwin/aime-hotkey-talk/contents/code/main.js" "toggleListen"
check "$ROOT/branding/image/kwin/aime-hotkey-type/contents/code/main.js" "showTextBox"
check "$ROOT/branding/image/ollama.service" "OLLAMA_HOST=127.0.0.1:11434"
check "$ROOT/packages/amd64/ci.list.chroot" "qdbus-qt6"
if grep -Rns 'NOPASSWD' "$ROOT/installer" "$ROOT/branding" "$ROOT/firstboot" 2>/dev/null | grep -qi 'aime'; then
	echo "AIME must not have passwordless root" >&2
	fail=1
fi
if ! "$ROOT/scripts/fetch-aime-flatpak.sh" --self-test; then
	fail=1
fi
check "$ROOT/firstboot/cyberdeck-extras" "cyberdeck_extra_apt_sources"
check "$ROOT/installer/cyberdeck-chrome-install" "cyberdeck_chrome_apt_source"
check "$ROOT/installer/cyberdeck-apply-image" "cyberdeck_brave_apt_source"
check "$ROOT/installer/cyberdeck-apply-image" "cyberdeck-kernel-boot-clean"
check "$ROOT/installer/cyberdeck-installed-fix" "cyberdeck-kernel-boot-clean"
check "$ROOT/installer/cyberdeck-installed-fix" "vmlinuz-6"
check "$ROOT/branding/image/meshtasticd.service.d/cyberdeck.conf" "ConditionPathExistsGlob"
check "$ROOT/branding/image/udev/80-cyberdeck-meshtastic.rules" "meshtasticd.service"
check "$ROOT/branding/image/clamav-freshclam.service.d/cyberdeck.conf" "network-online.target"
check "$ROOT/installer/cyberdeck-freshclam" "no default route"
check "$ROOT/branding/image/cyberdeck-lan-firewall.service" "graphical.target"
check "$ROOT/build/amd64/auto/config" "9100-cyberdeck-glx-auto"
check "$ROOT/build/amd64/auto/config" "update-alternatives --auto glx"
check "$ROOT/installer/cyberdeck-session-fallback" "must be root"
check "$ROOT/firstboot/cyberdeck-display-refresh" "display-refresh-applied"
check "$ROOT/branding/image/cyberdeck-hardware.pref" "Pin-Priority: -1"
if grep -q 'Wants=docker' "$ROOT/branding/image/cyberdeck-lan-firewall.service"; then
	echo "firewall unit still pulls docker onto the boot path" >&2
	fail=1
fi
if grep -Rns 'NOPASSWD' "$ROOT/installer" "$ROOT/branding" "$ROOT/firstboot" "$ROOT/build/amd64/auto" 2>/dev/null | grep -q 'session-fallback'; then
	echo "passwordless sudo for cyberdeck-session-fallback" >&2
	fail=1
fi
if grep -q '/etc/apt/sources.list.d/brave.sources' "$ROOT/firstboot/cyberdeck-extras" "$ROOT/firstboot/cyberdeck-apt-source.sh"; then
	echo "a second brave.sources file is still written" >&2
	fail=1
fi
if ! "$ROOT/firstboot/cyberdeck-display-refresh" --self-test; then
	fail=1
fi
if ! "$ROOT/scripts/check-installer-pages.sh"; then
	fail=1
fi
if ! "$ROOT/scripts/test-nvidia-session.sh"; then
	fail=1
fi
if ! python3 "$ROOT/scripts/test-alpha3.py"; then
	fail=1
fi
if ! "$ROOT/packages/nvidia-update/cyberdeck-nvidia-update" --self-test; then
	fail=1
fi
if ! "$ROOT/packages/nvidia-update/cyberdeck-display-scale" --self-test; then
	fail=1
fi
check "$ROOT/packages/nvidia-update/cyberdeck-nvidia-rollback" "restore-home"
check "$ROOT/packages/nvidia-update/cyberdeck-display-scale" "2560x1440"
if grep -Rns 'NOPASSWD' "$ROOT/packages/nvidia-update" "$ROOT/installer/cyberdeck-nvidia-install" >/dev/null 2>&1; then
	echo "NVIDIA updater must not install passwordless sudo" >&2
	fail=1
fi
if [ "$fail" -ne 0 ]; then
	exit 1
fi
echo "Beta 2 tree checks passed."
