#!/bin/sh
# CI test for the Install Extras fixes (RC1.2): live-medium source strip, man dirs,
# lock timeout, "already installed" is success, stderr reaches the log, and the
# extras scripts use the shared helpers.
set -eu
ROOT=$(CDPATH='' cd -- "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d); trap 'rm -rf "${tmp}"' EXIT
export CYBERDECK_APT_ROOT=${tmp}/root
mkdir -p "${tmp}/root/etc/apt/sources.list.d" "${tmp}/root/usr/share/man"
printf 'deb file:/run/live/medium trixie main\ndeb http://deb.debian.org/debian trixie main\n' > "${tmp}/root/etc/apt/sources.list"
printf 'deb file:/run/live/medium trixie main\n' > "${tmp}/root/etc/apt/sources.list.d/debian-live-media.list"
printf 'Types: deb\nURIs: file:/run/live/medium\nSuites: trixie\n' > "${tmp}/root/etc/apt/sources.list.d/live.sources"
printf 'Types: deb\nURIs: http://deb.debian.org/debian\nSuites: trixie\n' > "${tmp}/root/etc/apt/sources.list.d/debian.sources"
# shellcheck source=/dev/null
. "${ROOT}/firstboot/cyberdeck-apt-repair.sh"
cyberdeck_apt_prepare >/dev/null
cyberdeck_apt_prepare >/dev/null   # idempotent
if grep -rq '/run/live/medium' "${tmp}/root/etc/apt"; then echo "live medium source survived" >&2; exit 1; fi
grep -q 'deb.debian.org' "${tmp}/root/etc/apt/sources.list"
test -f "${tmp}/root/etc/apt/sources.list.d/debian.sources"
test ! -e "${tmp}/root/etc/apt/sources.list.d/debian-live-media.list"
for n in 1 2 3 4 5 6 7 8; do test -d "${tmp}/root/usr/share/man/man${n}"; done
grep -q 'DPkg::Lock::Timeout "600"' "${tmp}/root/etc/apt/apt.conf.d/90cyberdeck-lock-timeout"
# "already installed" counts as success, anything else keeps its exit code and output
eval "$(sed -n '/^flatpak_install_ok() {/,/^}/p' "${ROOT}/firstboot/cyberdeck-extras-install")"
ai() { echo "error: app io.example/x is already installed" >&2; return 1; }
bad() { echo "error: no such remote" >&2; return 3; }
fine() { echo "installed"; return 0; }
flatpak_install_ok ai >/dev/null
flatpak_install_ok fine >/dev/null
if flatpak_install_ok bad >/dev/null; then echo "a real flatpak failure was hidden" >&2; exit 1; fi
# the extras installer wires the helpers in, and captures stderr in the log
X=${ROOT}/firstboot/cyberdeck-extras-install
grep -q 'cyberdeck_apt_prepare' "${X}"
grep -q 'cyberdeck_apt_finish' "${X}"
grep -q 'cyberdeck_ensure_desktop_file_utils' "${X}"
grep -q 'flock' "${X}"
grep -q 'out=\$( ( set -e; install_pkg "${pkg}" ) 2>&1 )' "${X}"
if grep -q '^	) 2>&1; then' "${X}"; then echo "stderr is not captured (2>&1 is on the assignment)" >&2; exit 1; fi
grep -q 'apt-repair.sh' "${ROOT}/firstboot/cyberdeck-extras"
grep -q -- '--batch --yes --dearmor' "${ROOT}/firstboot/cyberdeck-ai-tools"
grep -q 'first normal' "${ROOT}/firstboot/cyberdeck-ai-tools"
if grep -n '^	apt-get update$' "${ROOT}/firstboot/cyberdeck-ai-tools" "${ROOT}/firstboot/cyberdeck-artex-install"; then
	echo "apt-get update must not stop the install under set -e" >&2; exit 1
fi
# the images ship the helper, the lock timeout and desktop-file-utils; man dirs survive the Lite strip
grep -q 'apt-repair.sh' "${ROOT}/build/amd64/auto/config"
grep -q '90cyberdeck-lock-timeout' "${ROOT}/build/amd64/auto/config"
grep -qx 'desktop-file-utils' "${ROOT}/packages/amd64/lite.list.chroot"
grep -q 'usr/share/man/man' "${ROOT}/build/amd64/config/hooks/normal/0500-cyberdeck-image.hook.chroot"
grep -q 'cyberdeck-apt-finalize' "${ROOT}/installer/calamares/modules/shellprocess@hwcheck.conf"
echo "apt repair checks passed"
