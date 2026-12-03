#!/bin/sh
# Fail when a built system still shows Debian in the places a user sees.
# --source checks the git tree. The default checks the machine it runs on.
set -eu
mode=${1:-installed}
fail=0
bad() {
	echo "debian branding: $*" >&2
	fail=1
}

if [ "${mode}" = "--source" ]; then
	root=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
	grub=$(cat "${root}/branding/image/grub-cyberdeck.cfg")
	printf '%s\n' "${grub}" | grep -q 'GRUB_BACKGROUND=' || bad "GRUB_BACKGROUND is unset"
	printf '%s\n' "${grub}" | grep -q 'quiet' || bad "quiet splash is missing for NVIDIA"
	if printf '%s\n' "${grub}" | grep -q ceratopsian; then
		bad "grub defaults mention ceratopsian"
	fi
	if grep -q 'uname -snrvm' "${root}/branding/image/10-uname"; then
		bad "10-uname prints the stock identity line"
	fi
	grep -q 'LookAndFeelPackage=org.cyberdeck.desktop' "${root}/branding/image/kdeglobals" || bad "Plasma theme is not Cyberdeck"
	grep -q 'debian-logo.png' "${root}/installer/cyberdeck-debrand" || bad "plymouth logo is not diverted"
	grep -q 'Theme=cyberdeck' "${root}/installer/cyberdeck-debrand" || bad "plymouth default theme is not set"
	if [ "${fail}" -ne 0 ]; then
		exit 1
	fi
	echo "PASS debian branding source check"
	exit 0
fi

theme=$(update-alternatives --query desktop-theme 2>/dev/null | awk '/^Value:/ { print $2; exit }')
case "${theme}" in
	*cyberdeck*) ;;
	*) bad "desktop-theme is ${theme:-missing}" ;;
esac
logos=$(update-alternatives --query vendor-logos 2>/dev/null | awk '/^Value:/ { print $2; exit }')
case "${logos}" in
	*cyberdeck*|*vendor-logos*) ;;
	*) bad "vendor-logos is ${logos:-missing}" ;;
esac
if [ -e /usr/share/plasma/look-and-feel/org.debian.desktop/metadata.json ]; then
	if ! dpkg-divert --list /usr/share/plasma/look-and-feel/org.debian.desktop/metadata.json 2>/dev/null | grep -q metadata.json; then
		bad "Debian Plasma theme metadata is not diverted"
	fi
fi
for f in /usr/share/plymouth/debian-logo.png /usr/share/plymouth/plymouthd.defaults; do
	if [ -e "${f}" ] && ! dpkg-divert --list "${f}" 2>/dev/null | grep -q "${f}"; then
		bad "${f} is not diverted"
	fi
done
if [ -f /usr/share/plymouth/plymouthd.defaults ] && ! grep -q '^Theme=cyberdeck' /usr/share/plymouth/plymouthd.defaults; then
	bad "plymouthd.defaults is not Theme=cyberdeck"
fi
if [ -d /usr/share/wallpapers ]; then
	for w in /usr/share/wallpapers/*; do
		[ -L "${w}" ] || continue
		case "$(readlink "${w}")" in
			../desktop-base/*) bad "Debian wallpaper still visible: ${w}" ;;
		esac
	done
fi
if [ -f /etc/update-motd.d/10-uname ] && grep -q 'uname -snrvm' /etc/update-motd.d/10-uname; then
	bad "10-uname prints uname -snrvm"
fi
if [ -f /boot/grub/grub.cfg ] && grep -q ceratopsian /boot/grub/grub.cfg; then
	bad "grub.cfg contains ceratopsian"
fi
for csv in /boot/efi/EFI/*/BOOTX64.CSV; do
	[ -f "${csv}" ] || continue
	case "${csv}" in
		*/EFI/[Bb][Oo][Oo][Tt]/*) continue ;;
	esac
	if iconv -f UTF-16 -t UTF-8 "${csv}" 2>/dev/null | grep -qi debian; then
		bad "EFI label still says debian: ${csv}"
	fi
done
if [ "${fail}" -ne 0 ]; then
	exit 1
fi
echo "PASS debian branding"
