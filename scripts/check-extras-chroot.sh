#!/bin/bash
# CI: run the real Install Extras installer inside a chroot of the built image (RC1.2).
# Starts the chroot with the faults seen on the rc1.1 test machines:
#   - a stale file:/run/live/medium apt source
#   - no /usr/share/man/man1
# then installs one small apt extra and checks the installer repaired them,
# left dpkg clean, and exited 0. Usage: check-extras-chroot.sh <image.iso>
# Needs root, xorriso, unsquashfs and network. Exits 77 (skip) if the squashfs
# cannot be read; any other failure is a real failure.
set -u
iso=${1:?usage: check-extras-chroot.sh <image.iso>}
work=$(mktemp -d)
root=${work}/root
cleanup() {
	for m in dev/pts dev proc sys run; do umount -l "${root}/${m}" 2>/dev/null || true; done
	rm -rf "${work}"
}
trap cleanup EXIT
if ! xorriso -osirrox on -indev "${iso}" -extract /live/filesystem.squashfs "${work}/fs.squashfs" >/dev/null 2>&1; then
	echo "::warning::could not read /live/filesystem.squashfs; extras chroot test skipped"
	exit 77
fi
if ! unsquashfs -no-progress -d "${root}" "${work}/fs.squashfs" >/dev/null 2>&1; then
	echo "::warning::could not unpack the image; extras chroot test skipped"
	exit 77
fi
rm -f "${work}/fs.squashfs"
fail=0
check() { if ! "$@"; then echo "FAIL: $*"; fail=1; fi; }
for p in usr/sbin/cyberdeck-extras-install usr/lib/cyberdeck/apt-repair.sh usr/sbin/cyberdeck-hwcheck; do
	check test -e "${root}/${p}"
done
check grep -q 'DPkg::Lock::Timeout' "${root}/etc/apt/apt.conf.d/90cyberdeck-lock-timeout"
check test -x "${root}/usr/bin/update-desktop-database"
# put the rc1.1 faults back
rm -rf "${root}"/usr/share/man/man[1-8]
printf 'deb file:/run/live/medium trixie main\n' > "${root}/etc/apt/sources.list.d/debian-live-media.list"
cp /etc/resolv.conf "${root}/etc/resolv.conf" 2>/dev/null || true
mount -t proc proc "${root}/proc"
mount --rbind /sys "${root}/sys"; mount --rbind /dev "${root}/dev"; mount -t tmpfs tmpfs "${root}/run"
log=/var/log/cyberdeck-extras-install.log
if chroot "${root}" env CYBERDECK_EXTRAS_SCOPE=system DEBIAN_FRONTEND=noninteractive \
	/usr/sbin/cyberdeck-extras-install kdeconnect; then
	echo "extras installer exited 0"
else
	echo "FAIL: extras installer exited non-zero"; tail -n 40 "${root}${log}" 2>/dev/null; fail=1
fi
check test ! -e "${root}/etc/apt/sources.list.d/debian-live-media.list"
if grep -rq '/run/live/medium' "${root}/etc/apt"; then echo "FAIL: live-medium source still present"; fail=1; fi
check test -d "${root}/usr/share/man/man1"
audit=$(chroot "${root}" dpkg --audit 2>&1)
if [ -n "${audit}" ]; then echo "FAIL: dpkg --audit not clean:"; echo "${audit}"; fail=1; fi
chroot "${root}" dpkg -s kdeconnect 2>/dev/null | grep -q 'Status: install ok installed' || { echo "FAIL: kdeconnect not installed"; fail=1; }
# a package whose postinst needs man1 and a Java runtime installs cleanly afterwards
if ! chroot "${root}" env DEBIAN_FRONTEND=noninteractive apt-get install -y openjdk-21-jre-headless >/dev/null 2>&1; then
	echo "FAIL: openjdk-21-jre-headless did not install"; fail=1
fi
[ "$(chroot "${root}" dpkg --audit 2>&1 | wc -l)" = 0 ] || { echo "FAIL: dpkg --audit after openjdk"; fail=1; }
if [ "${fail}" = 0 ]; then echo "extras chroot test passed"; else echo "extras chroot test FAILED"; fi
exit "${fail}"
