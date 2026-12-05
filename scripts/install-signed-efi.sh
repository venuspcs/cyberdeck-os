#!/bin/sh
# Install Debian's signed shim and signed GRUB into an EFI tree.
# Usage: install-signed-efi.sh DEST [CHROOT]
# DEST is the directory that will contain EFI/ (the ISO root or an efi.img extract).
set -eu

if [ "${1:-}" = "--self-test" ]; then
	root=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
	tmp=$(mktemp -d)
	if ! "$0" "${tmp}" /; then
		echo "could not install the signed EFI pair from this machine" >&2
		rm -rf "${tmp}"
		exit 1
	fi
	"${root}/scripts/check-secure-boot-efi.sh" "${tmp}"
	rm -rf "${tmp}"
	echo "signed EFI install self-test passed"
	exit 0
fi

dest=${1:-}
chroot=${2:-}
if [ -z "${dest}" ]; then
	echo "usage: install-signed-efi.sh DEST [CHROOT]" >&2
	exit 2
fi

pick() {
	for file in "$@"; do
		if [ -f "${file}" ]; then
			printf '%s\n' "${file}"
			return 0
		fi
	done
	return 1
}

shim=$(pick \
	"${chroot}/usr/lib/shim/shimx64.efi.signed" \
	/usr/lib/shim/shimx64.efi.signed) || {
	echo "Debian shim-signed (shimx64.efi.signed) was not found." >&2
	exit 1
}
grub=$(pick \
	"${chroot}/usr/lib/grub/x86_64-efi-signed/grubx64.efi.signed" \
	/usr/lib/grub/x86_64-efi-signed/grubx64.efi.signed) || {
	echo "Debian grub-efi-amd64-signed (grubx64.efi.signed) was not found." >&2
	exit 1
}

mkdir -p "${dest}/EFI/boot" "${dest}/EFI/debian"
cp -f "${shim}" "${dest}/EFI/boot/bootx64.efi"
cp -f "${grub}" "${dest}/EFI/boot/grubx64.efi"
cp -f "${grub}" "${dest}/EFI/debian/grubx64.efi"
mm=${shim%/*}/mmx64.efi.signed
if [ -f "${mm}" ]; then
	cp -f "${mm}" "${dest}/EFI/boot/mmx64.efi"
fi
cat > "${dest}/EFI/debian/grub.cfg" <<'EOF'
search --file --set=root /.disk/info
set prefix=($root)/boot/grub
source $prefix/grub.cfg
EOF
echo "signed EFI: shim $(basename "${shim}") grub $(basename "${grub}") -> ${dest}/EFI"
