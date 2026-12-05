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
grep -q 'flatpak run io.github.venuspcs.AIME' "$here/cyberdeck-aime-open"
tmp=$(mktemp -d)
mkdir -p "${tmp}/bin"
printf '%s\n' 'https://github.com/venuspcs/cyberdeck-os/releases?q=aime' > "${tmp}/aime-url"
cat > "${tmp}/bin/flatpak" <<'EOF'
#!/bin/sh
case "$1" in
	info)
		if [ "${FLATPAK_INSTALLED:-}" = 1 ]; then
			exit 0
		fi
		exit 1
		;;
	run)
		printf '%s\n' "$*" > "${AIME_OPEN_LOG}"
		exit 0
		;;
esac
exit 1
EOF
cat > "${tmp}/bin/xdg-open" <<'EOF'
#!/bin/sh
printf '%s\n' "$*" > "${AIME_OPEN_LOG}"
exit 0
EOF
chmod 755 "${tmp}/bin/"*
export PATH="${tmp}/bin:${PATH}"
export AIME_OPEN_LOG="${tmp}/opened"
export CYBERDECK_AIME_URL_FILE="${tmp}/aime-url"
FLATPAK_INSTALLED=1 "$here/cyberdeck-aime-open"
grep -qx 'run io.github.venuspcs.AIME' "${AIME_OPEN_LOG}"
: > "${AIME_OPEN_LOG}"
FLATPAK_INSTALLED=0 "$here/cyberdeck-aime-open"
grep -qx 'https://github.com/venuspcs/cyberdeck-os/releases?q=aime' "${AIME_OPEN_LOG}"
rm -rf "${tmp}"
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
