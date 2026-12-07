#!/bin/sh
# Lite stays a repair live image. Full keeps its apps. Both AMD64 images
# share the boot package list. ARM images are not part of this check.
set -eu
here=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
root=$(CDPATH= cd -- "$here/../.." && pwd)
lite=$(cat "$here/lite.list.chroot")
full=$(cat "$here/full.list.chroot")
boot=$(cat "$here/boot.list.chroot")
cfg=$(cat "$root/build/amd64/auto/config")
cfg_file="$root/build/amd64/auto/config"

for name in gparted testdisk smartmontools e2fsprogs dosfstools ntfs-3g konsole dolphin kate network-manager wpasupplicant wireless-regdb cracklib-runtime plasma-discover packagekit kde-spectacle kde-config-gtk-style kde-config-screenlocker pipewire pipewire-pulse pipewire-alsa wireplumber plasma-pa alsa-utils alsa-ucm-conf firmware-sof-signed powerdevil kscreen bluedevil kinfocenter xdg-desktop-portal-kde plasma-systemmonitor maliit-keyboard iproute2 systemd-zram-generator calamares desktop-file-utils; do
	printf '%s\n' "$lite" | grep -qx "$name"
done
if printf '%s\n' "$lite" | grep -Eq '^(firefox-esr|chromium|vlc|flatpak|podman)$'; then
	echo 'lite list still has a removed package' >&2
	exit 1
fi
printf '%s\n' "$full" | grep -qx libreoffice
printf '%s\n' "$full" | grep -qx libreoffice-kf6
printf '%s\n' "$(cat "$here/ci.list.chroot")" | grep -qx libreoffice-kf6
# RC2: both editions ship these (Lite parity; Ghidra 12.2 needs Java 25; the manual opens in Okular).
for name in openjdk-25-jdk okular cheese libreoffice-writer libreoffice-calc libreoffice-impress libreoffice-plasma python3-pyqt6; do
	printf '%s\n' "$lite" | grep -qx "$name" || { echo "Lite must ship $name (RC2)" >&2; exit 1; }
	printf '%s\n' "$full" | grep -qx "$name" || { echo "Full must ship $name (RC2)" >&2; exit 1; }
done
printf '%s\n' "$lite" | grep -qx ffmpeg || { echo "Lite must ship ffmpeg (Convert to MP4)" >&2; exit 1; }
printf '%s\n' "$full" | grep -qx ffmpeg || { echo "Full must ship ffmpeg (Convert to MP4)" >&2; exit 1; }
printf '%s\n' "$full" | grep -qx vlc
printf '%s\n' "$boot" | grep -qx shim-signed
printf '%s\n' "$boot" | grep -qx grub-efi-ia32-bin
if printf '%s\n' "$boot" | grep -Eq '^(grub-pc|grub-efi-amd64|grub-efi-ia32)$'; then
	echo 'the grub meta packages conflict and cannot be installed together' >&2
	exit 1
fi
printf '%s\n' "$boot" | grep -qx xserver-xorg-video-vesa
printf '%s\n' "$boot" | grep -qx firmware-linux-nonfree
if printf '%s\n' "$boot" | grep -v '^#' | grep -E -q 'x86-64-v[23]'; then
	echo 'boot list requests a v2 or v3 kernel' >&2
	exit 1
fi
printf '%s\n' "$cfg" | grep -q 'uefi-secure-boot enable'
printf '%s\n' "$cfg" | grep -q 'COMPRESSION=xz'
printf '%s\n' "$cfg" | grep -q 'COMPRESSION=gzip'
printf '%s\n' "$cfg" | grep -q 'nomodeset'
grep -q bootia32.efi "$root/build/amd64/config/hooks/normal/0820-cyberdeck-boot-entries.hook.binary"
grep -q 'not applied to ARM64' "$root/devices/README.md"
if printf '%s\n' "$cfg" | grep -q 'cyberdeck-welcome-autostart.desktop'; then
	echo 'Project Nomad must not auto-start its installer' >&2
	exit 1
fi
grep -q 'cyberdeck-nomad-setup --force' "$root/branding/image/desktop/Project-Nomad-Setup.desktop"
if grep -q 'Open-WebUI.desktop" /etc/skel' "$root/installer/cyberdeck-apply-image"; then
	echo 'Open WebUI icon must wait for Project Nomad' >&2
	exit 1
fi
grep -q 'cyberdeck-nomad-icons' "$root/firstboot/cyberdeck-nomad-setup"
grep -q 'usr/share/cyberdeck/extras-catalog.txt' "$root/build/amd64/auto/config"
grep -q -- '--separate-output' "$root/firstboot/cyberdeck-extras-gui"
grep -q 'package}" = artex ] && state=on' "$root/firstboot/cyberdeck-extras-gui"
grep -q "InputMethod=/usr/share/applications/com.github.maliit.keyboard.desktop" "$root/branding/image/kwinrc"
grep -q "aime-hotkey-talkEnabled" "$root/branding/image/kwinrc"
for pk in sddm-theme-breeze qtwayland5 hunspell-en-us; do printf "%s\n" "$lite" | grep -qx $pk; done
grep -qx sddm-theme-breeze "$here/ci.list.chroot"
grep -q "themes/breeze/Main.qml" "$root/build/amd64/config/hooks/normal/0600-cyberdeck-apply.hook.chroot"
for f in firstboot/cyberdeck-gpu installer/cyberdeck-installed-fix build/amd64/config/hooks/normal/0600-cyberdeck-apply.hook.chroot; do grep -q "install -d -o sddm -g sddm /var/lib/sddm" "$root/$f"; done
grep -q "cyberdeck-sddm.conf" "$root/build/amd64/auto/config"
grep -q "theme.conf.user" "$root/installer/cyberdeck-apply-image"
grep -q -- '--memtest memtest86+' "$root/build/amd64/auto/config"
grep -q 'InputMethod=qtvirtualkeyboard' "$root/branding/image/sddm-cyberdeck.conf"
grep -q 'Fingerprint=false' "$root/branding/image/kscreenlockerrc"
grep -q '^Theme=oxygen$' "$root/branding/image/kdeglobals"
grep -q 'DisableWhenMousePluggedIn=true' "$root/branding/image/kcminputrc"
grep -qx xinput-calibrator "$here/ci.list.chroot"
grep -qx xinput-calibrator "$here/lite.list.chroot"
grep -qx xinput "$here/ci.list.chroot"
grep -qx xinput "$here/lite.list.chroot"
grep -qx conky-all "$here/lite.list.chroot"
grep -qx conky-all "$here/ci.list.chroot"
grep -qx conky-all "$here/alpha3.list.chroot"
grep -q 'Theme oxygen' "$root/branding/image/plasma-workspace-env-sound.sh"
grep -qx oxygen-sounds "$here/ci.list.chroot"
grep -qx oxygen-sounds "$here/lite.list.chroot"
grep -qx ocean-sound-theme "$here/ci.list.chroot"
grep -qx sound-theme-freedesktop "$here/ci.list.chroot"
grep -q 'dialout' "$root/installer/calamares/modules/users.conf"
# AIME is not bundled in the ISO; it installs through Install Extras.
grep -q 'aime-flatpak' "$root/branding/image/extras-catalog.txt" || { echo 'AIME must be an Install Extras option' >&2; exit 1; }
if grep -q 'AIME-SHA256SUMS' "$cfg_file"; then echo 'AIME must not be bundled in the ISO config' >&2; exit 1; fi
# RC1.2: no Extras page in the installer. Extras come from Install Extras only.
if grep -q 'packagechooser' "$root/installer/calamares/settings.conf"; then echo 'installer must not have an Extras page' >&2; exit 1; fi
if [ -e "$root/installer/calamares/modules/cyberdeckextras" ] || ls "$root"/installer/calamares/modules/packagechooser*.conf >/dev/null 2>&1; then echo 'Extras installer module files must be gone' >&2; exit 1; fi
grep -q 'cyberdeck-os-amd64-full.hybrid.iso.part-' "$root/.github/workflows/release.yml"
grep -q 'cyberdeck-os-amd64-lite.hybrid.iso.part-' "$root/.github/workflows/release.yml"
if grep -q 'cyberdeck-os-amd64-amd64.hybrid.iso.part' "$root/.github/workflows/release.yml"; then
	echo 'release asset glob still uses the old amd64-amd64 name' >&2
	exit 1
fi
if grep -q 'plymouth-set-default-theme cyberdeck-sitebg' "$root/installer/cyberdeck-apply-image"; then
	echo 'optional Plymouth theme must not become the default' >&2
	exit 1
fi
grep -q '/usr/share/sddm/themes/breeze/theme.conf.sitebg' "$root/installer/cyberdeck-apply-image"
if grep -q 'theme.conf.sitebg" /usr/share/sddm/themes/breeze/theme.conf.user' "$root/installer/cyberdeck-apply-image"; then
	echo 'optional SDDM background must not replace the default' >&2
	exit 1
fi
if grep -q 'branding/image/cyberdeck.sources' "$root/installer/cyberdeck-apply-image"; then
	echo 'do not copy cyberdeck.sources over the keyring conffile' >&2
	exit 1
fi
while read -r name; do
	case "${name}" in
		""|\#*) continue ;;
	esac
	printf '%s\n' "$lite" | grep -qx "$name"
	printf '%s\n' "$(cat "$here/ci.list.chroot")" | grep -qx "$name"
done < "$here/beta31.list"
echo PASS amd64 profiles
