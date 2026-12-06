#!/bin/bash
# Build the RC1.1 -> RC1.2 in-place upgrade: one script with the fixed files inside.
# Usage: scripts/build-upgrade.sh <outdir>   -> <outdir>/rc1.2-inplace.sh and its .sha256
set -eu
ROOT=$(CDPATH='' cd -- "$(dirname "$0")/.." && pwd)
out=${1:?usage: build-upgrade.sh <outdir>}
mkdir -p "${out}"
stage=$(mktemp -d); trap 'rm -rf "${stage}"' EXIT
put() { install -D -m "$3" "${ROOT}/$1" "${stage}/$2"; }
put firstboot/cyberdeck-apt-repair.sh usr/lib/cyberdeck/apt-repair.sh 0644
put firstboot/cyberdeck-extras-install usr/sbin/cyberdeck-extras-install 0755
put firstboot/cyberdeck-extras usr/sbin/cyberdeck-extras 0755
put firstboot/cyberdeck-ai-tools usr/sbin/cyberdeck-ai-tools 0755
put firstboot/cyberdeck-secureboot-sign usr/sbin/cyberdeck-secureboot-sign 0755
put firstboot/cyberdeck-secureboot-sign.desktop usr/share/applications/cyberdeck-secureboot-sign.desktop 0644
put firstboot/cyberdeck-apt-source.sh usr/lib/cyberdeck/apt-source.sh 0644
put installer/cyberdeck-chrome-install usr/sbin/cyberdeck-chrome-install 0755
put branding/image/cyberdeck-chrome.service etc/systemd/system/cyberdeck-chrome.service 0644
put branding/image/cyberdeck-chrome.timer etc/systemd/system/cyberdeck-chrome.timer 0644
put firstboot/cyberdeck-artex-install usr/sbin/cyberdeck-artex-install 0755
put branding/image/extras-catalog.txt usr/share/cyberdeck/extras-catalog.txt 0644
put firstboot/cyberdeck-catalog.sh usr/lib/cyberdeck/cyberdeck-catalog.sh 0644
put firstboot/cyberdeck-extras-gui usr/bin/cyberdeck-extras-gui 0755
put installer/meshtastic.sources usr/share/cyberdeck/meshtastic.sources 0644
put firstboot/cyberdeck-artex-start usr/sbin/cyberdeck-artex-start 0755
put firstboot/cyberdeck-artex.service usr/lib/systemd/system/cyberdeck-artex.service 0644
put firstboot/cyberdeck-ollama-install usr/sbin/cyberdeck-ollama-install 0755
put installer/cyberdeck-hwcheck usr/sbin/cyberdeck-hwcheck 0755
put installer/nvidia-kernel-policy usr/share/cyberdeck/nvidia-kernel-policy 0644
put branding/image/cyberdeck-hwcheck.service etc/systemd/system/cyberdeck-hwcheck.service 0644
put firstboot/cyberdeck-conky-session usr/bin/cyberdeck-conky-session 0755
put firstboot/cyberdeck-conky-toggle usr/bin/cyberdeck-conky-toggle 0755
gpg --dearmor < "${ROOT}/installer/meshtastic-obs.key" > "${stage}/usr/share/cyberdeck/meshtastic-archive-keyring.gpg"
chmod 0644 "${stage}/usr/share/cyberdeck/meshtastic-archive-keyring.gpg"
mkdir -p "${stage}/etc/apt/apt.conf.d"
printf '%s\n' 'DPkg::Lock::Timeout "600";' > "${stage}/etc/apt/apt.conf.d/90cyberdeck-lock-timeout"
cp "${ROOT}/scripts/rc1.2-inplace.sh.in" "${out}/rc1.2-inplace.sh"
tar --sort=name --mtime='2026-01-01 00:00Z' --owner=0 --group=0 --numeric-owner -C "${stage}" -czf - . | base64 -w 76 >> "${out}/rc1.2-inplace.sh"
chmod 0755 "${out}/rc1.2-inplace.sh"
( cd "${out}" && sha256sum rc1.2-inplace.sh > rc1.2-inplace.sh.sha256 )
bash -n "${out}/rc1.2-inplace.sh"
echo "built ${out}/rc1.2-inplace.sh"; cat "${out}/rc1.2-inplace.sh.sha256"
