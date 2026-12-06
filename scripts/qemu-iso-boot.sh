#!/bin/sh
# Boot one AMD64 hybrid ISO three ways and wait for the live desktop token.
# Modes: bios (SeaBIOS), uefi (OVMF), secure (OVMF with Secure Boot).
# Usage: scripts/qemu-iso-boot.sh ISO
set -eu
iso=${1:-}
if [ ! -f "${iso}" ]; then
	echo "usage: scripts/qemu-iso-boot.sh ISO" >&2
	exit 2
fi
if ! command -v qemu-system-x86_64 >/dev/null 2>&1; then
	echo "qemu-system-x86_64 is not installed" >&2
	exit 1
fi

code=""
vars=""
for f in \
	/usr/share/OVMF/OVMF_CODE_4M.fd \
	/usr/share/OVMF/OVMF_CODE.fd \
	/usr/share/ovmf/OVMF_CODE_4M.fd
do
	if [ -f "${f}" ]; then code=${f}; break; fi
done
for f in \
	/usr/share/OVMF/OVMF_VARS_4M.fd \
	/usr/share/OVMF/OVMF_VARS.fd \
	/usr/share/ovmf/OVMF_VARS_4M.fd
do
	if [ -f "${f}" ]; then vars=${f}; break; fi
done
seccode=""
for f in \
	/usr/share/OVMF/OVMF_CODE_4M.ms.fd \
	/usr/share/OVMF/OVMF_CODE.ms.fd \
	/usr/share/ovmf/OVMF_CODE_4M.ms.fd
do
	if [ -f "${f}" ]; then seccode=${f}; break; fi
done
if [ -z "${code}" ] || [ -z "${vars}" ] || [ -z "${seccode}" ]; then
	echo "OVMF firmware is missing (need CODE, VARS, and the .ms Secure Boot build)" >&2
	exit 1
fi

accel=tcg
if [ -w /dev/kvm ]; then accel=kvm; fi
logdir=$(mktemp -d)
fail=0

one() {
	mode=$1
	log="${logdir}/${mode}.log"
	extra=""
	case "${mode}" in
		bios) extra="" ;;
		uefi)
			cp "${vars}" "${logdir}/vars-${mode}.fd"
			extra="-drive if=pflash,format=raw,readonly=on,file=${code} -drive if=pflash,format=raw,file=${logdir}/vars-${mode}.fd"
			;;
		secure)
			cp "${vars}" "${logdir}/vars-${mode}.fd"
			extra="-drive if=pflash,format=raw,readonly=on,file=${seccode} -drive if=pflash,format=raw,file=${logdir}/vars-${mode}.fd"
			;;
		*) echo "unknown mode ${mode}" >&2; return 1 ;;
	esac
	# shellcheck disable=SC2086
	timeout 1200 qemu-system-x86_64 \
		-machine q35,accel=${accel} \
		-cpu qemu64 \
		-m 3072 \
		-smp 2 \
		-display none \
		-serial stdio \
		-monitor none \
		-no-reboot \
		-cdrom "${iso}" \
		-boot order=d \
		${extra} > "${log}" 2>&1 &
	pid=$!
	ready=1
	i=0
	while [ "${i}" -lt 240 ]; do
		# systemd colors the unit name, so the words are not adjacent.
		if [ "${mode}" = secure ] && grep -a -q -e 'Secure Boot Violation' -e 'Invalid signature' "${log}"; then
			echo "Secure Boot rejected the bootloader signature" >&2
			kill "${pid}" 2>/dev/null || true
			break
		fi
		if grep -a -q -e CYBERDECK-LIVE-READY -e 'sddm\.service' "${log}"; then
			ready=0
			kill "${pid}" 2>/dev/null || true
			break
		fi
		if ! kill -0 "${pid}" 2>/dev/null; then
			break
		fi
		i=$((i + 1))
		sleep 5
	done
	wait "${pid}" 2>/dev/null || true
	if [ "${ready}" -eq 0 ]; then
		echo "PASS ${mode} $(basename "${iso}")"
		return 0
	fi
	echo "FAIL ${mode} $(basename "${iso}")" >&2
	tail -n 40 "${log}" >&2 || true
	return 1
}

for mode in bios uefi secure; do
	if ! one "${mode}"; then
		fail=1
	fi
done

if ! xorriso -indev "${iso}" -find /EFI/boot/bootia32.efi >/dev/null 2>&1 \
	&& ! xorriso -indev "${iso}" -find /efi/boot/bootia32.efi >/dev/null 2>&1; then
	echo "FAIL bootia32.efi is not in $(basename "${iso}")" >&2
	fail=1
else
	echo "PASS bootia32.efi $(basename "${iso}")"
fi

rm -rf "${logdir}"
exit "${fail}"
