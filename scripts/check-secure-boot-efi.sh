#!/bin/sh
# Fail unless an EFI tree has Debian's signed shim, signed GRUB, and the
# ISO grub.cfg stub. DEST is a directory that contains EFI/.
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
	rm -rf "${tmp}"
	echo "secure boot EFI check passed"
	exit 0
fi

dest=${1:-}
if [ -z "${dest}" ] || [ ! -d "${dest}/EFI/boot" ]; then
	echo "usage: check-secure-boot-efi.sh DEST" >&2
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
if [ -f /usr/lib/shim/shimx64.efi.signed ] && ! cmp -s /usr/lib/shim/shimx64.efi.signed "${boot}"; then
	echo "bootx64.efi is not Debian's signed shim" >&2
	exit 1
fi
if [ -f /usr/lib/grub/x86_64-efi-signed/grubx64.efi.signed ] && ! cmp -s /usr/lib/grub/x86_64-efi-signed/grubx64.efi.signed "${grub}"; then
	echo "grubx64.efi is not Debian's signed GRUB" >&2
	exit 1
fi
if command -v sbverify >/dev/null 2>&1; then
	sbverify --list "${boot}" >/dev/null
	sbverify --list "${grub}" >/dev/null
fi
echo "secure boot EFI files ok in ${dest}"
