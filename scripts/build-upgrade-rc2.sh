#!/bin/bash
# Build the RC1.2 -> RC2 in-place upgrade: one script with the RC2 files inside.
# Usage: scripts/build-upgrade-rc2.sh <outdir>   -> <outdir>/rc2-inplace.sh and its .sha256
set -eu
ROOT=$(CDPATH='' cd -- "$(dirname "$0")/.." && pwd)
out=${1:?usage: build-upgrade-rc2.sh <outdir>}
mkdir -p "${out}"
stage=$(mktemp -d); trap 'rm -rf "${stage}"' EXIT
: > "${stage}/MANIFEST"
put() { install -D -m "$3" "${ROOT}/$1" "${stage}/$2"; printf '%s %s\n' "$2" "$3" >> "${stage}/MANIFEST"; }
put firstboot/cyberdeck-apt-repair.sh usr/lib/cyberdeck/apt-repair.sh 0644
put firstboot/cyberdeck-apt-source.sh usr/lib/cyberdeck/apt-source.sh 0644
put firstboot/cyberdeck-extras-install usr/sbin/cyberdeck-extras-install 0755
put firstboot/cyberdeck-extras usr/sbin/cyberdeck-extras 0755
put firstboot/cyberdeck-ai-tools usr/sbin/cyberdeck-ai-tools 0755
put firstboot/cyberdeck-extras-gui usr/bin/cyberdeck-extras-gui 0755
put firstboot/cyberdeck-catalog.sh usr/lib/cyberdeck/cyberdeck-catalog.sh 0644
put firstboot/cyberdeck-extras-recipes.sh usr/lib/cyberdeck/extras-recipes.sh 0644
put branding/image/extras-catalog.txt usr/share/cyberdeck/extras-catalog.txt 0644
put firstboot/cyberdeck-open-web usr/bin/cyberdeck-open-web 0755
put firstboot/cyberdeck-seeker usr/bin/cyberdeck-seeker 0755
put firstboot/cyberdeck-esphome-dashboard usr/bin/cyberdeck-esphome-dashboard 0755
put firstboot/cyberdeck-convert-mp4 usr/bin/cyberdeck-convert-mp4 0755
put branding/image/servicemenus/cyberdeck-convert-to-mp4.desktop usr/share/kio/servicemenus/cyberdeck-convert-to-mp4.desktop 0644
put firstboot/cyberdeck-steam-notice usr/bin/cyberdeck-steam-notice 0755
put firstboot/cyberdeck-steam-notice.desktop etc/xdg/autostart/cyberdeck-steam-notice.desktop 0644
put firstboot/cyberdeck-home-perms usr/sbin/cyberdeck-home-perms 0755
put firstboot/cyberdeck-menu-refresh usr/sbin/cyberdeck-menu-refresh 0755
put firstboot/cyberdeck-nvidia-flatpak-gl usr/sbin/cyberdeck-nvidia-flatpak-gl 0755
put firstboot/cyberdeck-home-perms.service etc/systemd/system/cyberdeck-home-perms.service 0644
put firstboot/cyberdeck-ollama-bridge.socket etc/systemd/system/cyberdeck-ollama-bridge.socket 0644
put firstboot/cyberdeck-ollama-bridge.service etc/systemd/system/cyberdeck-ollama-bridge.service 0644
put firstboot/cyberdeck-nomad-setup usr/sbin/cyberdeck-nomad-setup 0755
put firstboot/cyberdeck-nomad-autoinstall usr/sbin/cyberdeck-nomad-autoinstall 0755
put firstboot/cyberdeck-nvidia-container-toolkit usr/sbin/cyberdeck-nvidia-container-toolkit 0755
put branding/image/nvidia-container-toolkit-keyring.gpg usr/share/cyberdeck/nvidia-container-toolkit-keyring.gpg 0644
put control-panel/cyberdeck_ui.py usr/lib/cyberdeck/cyberdeck_ui.py 0644
put control-panel/cyberdeck-control-panel usr/bin/cyberdeck-control-panel 0755
put firstboot/cyberdeck-control-panel.desktop usr/share/applications/cyberdeck-control-panel.desktop 0644
put control-panel/cyberdeck-windows-picker usr/bin/cyberdeck-windows-picker 0755
put firstboot/cyberdeck-windows-picker.desktop usr/share/applications/cyberdeck-windows-picker.desktop 0644
put firstboot/cyberdeck-windows-picker-autostart.desktop etc/xdg/autostart/cyberdeck-windows-picker-autostart.desktop 0644
put firstboot/cyberdeck-nightvision usr/bin/cyberdeck-nightvision 0755
put firstboot/cyberdeck-waydroid usr/bin/cyberdeck-waydroid 0755
put firstboot/cyberdeck-waydroid.desktop usr/share/applications/cyberdeck-waydroid.desktop 0644
put branding/image/cyberdeck-binder.conf etc/modules-load.d/cyberdeck-binder.conf 0644
put branding/image/cyberdeck-binder-options.conf etc/modprobe.d/cyberdeck-binder.conf 0644
put firstboot/cyberdeck-sdrplay-setup usr/sbin/cyberdeck-sdrplay-setup 0755
put firstboot/cyberdeck-sdrplay usr/bin/cyberdeck-sdrplay 0755
put firstboot/cyberdeck-sdrplay.desktop usr/share/applications/cyberdeck-sdrplay.desktop 0644
put control-panel/cyberdeck-nightvision-tray usr/bin/cyberdeck-nightvision-tray 0755
put firstboot/cyberdeck-nightvision.desktop usr/share/applications/cyberdeck-nightvision.desktop 0644
put firstboot/cyberdeck-nightvision.desktop usr/share/kglobalaccel/cyberdeck-nightvision.desktop 0644
put firstboot/cyberdeck-nightvision-tray.desktop etc/xdg/autostart/cyberdeck-nightvision-tray.desktop 0644
put branding/image/color-schemes/CyberdeckNightVision.colors usr/share/color-schemes/CyberdeckNightVision.colors 0644
put branding/image/kglobalshortcutsrc etc/xdg/kglobalshortcutsrc 0644
put branding/image/menu/kf5-education.directory usr/local/share/desktop-directories/kf5-education.directory 0644
put branding/image/menu/cyberdeck-navigate.menu etc/xdg/menus/applications-merged/cyberdeck-navigate.menu 0644
put branding/image/Cyberdeck-OS-Manual.pdf usr/share/doc/cyberdeck-os/Cyberdeck-OS-Manual.pdf 0644
cp "${ROOT}/scripts/rc2-inplace.sh.in" "${out}/rc2-inplace.sh"
tar --sort=name --mtime='2026-01-01 00:00Z' --owner=0 --group=0 --numeric-owner -C "${stage}" -czf - . | base64 -w 76 >> "${out}/rc2-inplace.sh"
chmod 0755 "${out}/rc2-inplace.sh"
( cd "${out}" && sha256sum rc2-inplace.sh > rc2-inplace.sh.sha256 )
bash -n "${out}/rc2-inplace.sh"
echo "built ${out}/rc2-inplace.sh"; cat "${out}/rc2-inplace.sh.sha256"
