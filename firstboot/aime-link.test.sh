#!/bin/sh
# The OS image links to AIME. It does not install AIME.
set -eu
here=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
root=$(CDPATH= cd -- "$here/.." && pwd)
url=$(tr -d '[:space:]' < "$here/aime-url")
test "$url" = 'https://github.com/venuspcs/cyberdeck-os/releases?q=aime'
desktop=$(cat "$here/AIME-Offline-AI-Agent.desktop")
printf '%s\n' "$desktop" | grep -q 'Name=AIME - Offline AI Agent'
printf '%s\n' "$desktop" | grep -q 'Exec=/usr/bin/cyberdeck-aime-open'
if printf '%s\n' "$desktop" | grep -q 'releases?q=aime'; then
	echo 'the download address must live only in aime-url' >&2
	exit 1
fi
grep -q '/usr/share/cyberdeck/aime-url' "$here/cyberdeck-aime-open"
config=$(cat "$root/build/amd64/auto/config")
printf '%s\n' "$config" | grep -q 'firstboot/aime-url'
printf '%s\n' "$config" | grep -q 'AIME-Offline-AI-Agent.desktop'
printf '%s\n' "$config" | grep -q 'cyberdeck-zram-ensure'
if printf '%s\n' "$config" | grep -q 'packages/aime/host/aime-priv\|io.github.venuspcs.AIME.policy'; then
	echo 'the image config still installs AIME' >&2
	exit 1
fi
grep -q 'AIME-Offline-AI-Agent.desktop' "$here/live-sddm-autologin"
grep -q 'aime-offline-ai-agent.desktop' "$root/installer/cyberdeck-apply-image"
test -f "$root/packages/aime/assets/icons/hicolor/48x48/apps/io.github.venuspcs.AIME.png"
echo PASS aime link
