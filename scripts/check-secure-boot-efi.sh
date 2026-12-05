#!/bin/sh
# Fail unless an EFI tree has Debian's signed shim, signed GRUB, and the
# ISO grub.cfg stub. DEST is a directory that contains EFI/.
# Usage: check-secure-boot-efi.sh DEST [CHROOT]
# CHROOT is the image chroot that install-signed-efi.sh copied from. The files
# are compared with the chroot's copies first, then the host's, the same order
# the installer uses. On a CI runner the host is Ubuntu, so its shim differs
# from the Debian shim in the chroot.
set -eu

if [ "${1:-}" = "--self-test" ]; then
	root=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
	tmp=$(mktemp -d)
	mkdir -p "${tmp}/EFI/boot" "${tmp}/EFI/debian"
	printf 'not signed\n' > "${tmp}/EFI/boot/bootx64.efi"
	if "$0" "${tmp}"; then
		echo "an unsigned EFI tree was accepted" >&2
		rm -rf "${tmp}"
		exit 1
	fi
	"${root}/scripts/install-signed-efi.sh" "${tmp}" /
	"$0" "${tmp}"
	# A chroot whose signed files differ from the host's, like Debian's
	# shim on an Ubuntu runner, must be checked against the chroot.
	if [ -f /usr/lib/shim/shimx64.efi.signed ] && [ -f /usr/lib/grub/x86_64-efi-signed/grubx64.efi.signed ]; then
		fake=$(mktemp -d)
		mkdir -p "${fake}/usr/lib/shim" "${fake}/usr/lib/grub/x86_64-efi-signed" "${fake}/out"
		{ cat /usr/lib/shim/shimx64.efi.signed; printf 'chroot copy\n'; } > "${fake}/usr/lib/shim/shimx64.efi.signed"
		{ cat /usr/lib/grub/x86_64-efi-signed/grubx64.efi.signed; printf 'chroot copy\n'; } > "${fake}/usr/lib/grub/x86_64-efi-signed/grubx64.efi.signed"
		"${root}/scripts/install-signed-efi.sh" "${fake}/out" "${fake}" >/dev/null
		"$0" "${fake}/out" "${fake}"
		if "$0" "${fake}/out"; then
			echo "a shim that differs from the host's was accepted without its chroot" >&2
			rm -rf "${tmp}" "${fake}"
			exit 1
		fi
		rm -rf "${fake}"
	fi
	rm -rf "${tmp}"
	echo "secure boot EFI check passed"
	exit 0
fi

dest=${1:-}
chroot=${2:-}
if [ -z "${dest}" ] || [ ! -d "${dest}/EFI/boot" ]; then
	echo "usage: check-secure-boot-efi.sh DEST [CHROOT]" >&2
	exit 2
fi
boot="${dest}/EFI/boot/bootx64.efi"
grub="${dest}/EFI/boot/grubx64.efi"
stub="${dest}/EFI/debian/grub.cfg"
for file in "${boot}" "${grub}" "${stub}"; do
	if [ ! -s "${file}" ]; then
		echo "missing ${file}" >&2
		exit 1
	fi
done
grep -q 'search --file --set=root /.disk/info' "${stub}"
grep -q 'set prefix=($root)/boot/grub' "${stub}"
grep -q 'source $prefix/grub.cfg' "${stub}"
# The reference is the first copy that exists: the chroot's, then the host's.
want_shim=
for file in "${chroot}/usr/lib/shim/shimx64.efi.signed" /usr/lib/shim/shimx64.efi.signed; do
	if [ -f "${file}" ]; then
		want_shim=${file}
		break
	fi
done
want_grub=
for file in "${chroot}/usr/lib/grub/x86_64-efi-signed/grubx64.efi.signed" /usr/lib/grub/x86_64-efi-signed/grubx64.efi.signed; do
	if [ -f "${file}" ]; then
		want_grub=${file}
		break
	fi
done
if [ -n "${want_shim}" ] && ! cmp -s "${want_shim}" "${boot}"; then
	echo "bootx64.efi is not Debian's signed shim (${want_shim})" >&2
	exit 1
fi
if [ -n "${want_grub}" ] && ! cmp -s "${want_grub}" "${grub}"; then
	echo "grubx64.efi is not Debian's signed GRUB (${want_grub})" >&2
	exit 1
fi
if command -v sbverify >/dev/null 2>&1; then
	sbverify --list "${boot}" >/dev/null
	sbverify --list "${grub}" >/dev/null
fi
echo "secure boot EFI files ok in ${dest}"
