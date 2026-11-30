#!/bin/sh
# Inside one distro container: install Flatpak, install the bundle, run the first-run check.
set -eu
manager=${1:-}
bundle=${2:-/bundle/AIME.flatpak}
export DEBIAN_FRONTEND=noninteractive
case "$manager" in
	apt)
		apt-get update
		apt-get install -y flatpak python3 ca-certificates dbus passwd
		;;
	dnf)
		dnf install -y flatpak python3 ca-certificates dbus shadow-utils
		;;
	pacman)
		pacman -Sy --noconfirm archlinux-keyring
		pacman -S --needed --noconfirm flatpak python ca-certificates dbus shadow
		;;
	*)
		echo "unsupported manager: $manager" >&2
		exit 2
		;;
esac
py=python3
command -v python3 >/dev/null 2>&1 || py=python
flatpak remote-add --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
flatpak install -y --noninteractive flathub org.freedesktop.Platform//25.08
flatpak install -y --noninteractive "$bundle"
"$py" /src/packages/aime/desktop/firstrun.py --check --expect-manager "$manager"
id tester >/dev/null 2>&1 || useradd --create-home tester
su tester -c "dbus-run-session -- flatpak run --command=python3 io.github.venuspcs.AIME /app/lib/aime/desktop/firstrun.py --check --expect-manager '$manager'"
echo "PASS distro $manager"
