#!/bin/sh
# Feasibility only. Does not change the ISO, the kernel pin, or GRUB.
# Builds nvidia-kernel-open-dkms from the pinned CUDA repo against
# linux-headers-amd64 from Debian 13 trixie-backports.
# Needs root, and CYBERDECK_NVIDIA_KERNEL_TEST=1 or a GitHub Actions run.
# A skip is not a pass. This script was not run to completion here.
set -u

ROOT=$(CDPATH='' cd -- "$(dirname "$0")/.." && pwd)
# shellcheck disable=SC1091
. "${ROOT}/packages/nvidia-update/lib.sh"
cyberdeck_nv_load_env "${ROOT}/packages/nvidia-update/nvidia-driver.env" || exit 1
LOG=${CYBERDECK_NVIDIA_KERNEL_LOG:-${ROOT}/nvidia-kernel-73.log}
KEY=${ROOT}/packages/nvidia-update/cuda-archive-keyring.gpg

note() {
	printf '%s\n' "$*" | tee -a "${LOG}"
}

finish() {
	status=$1
	note "RESULT ${status}"
	note "kernel-pin unchanged: image default stays 6.12"
	note "nvidia package pin: ${CYBERDECK_NVIDIA_VERSION}"
	if [ "${status}" = PASS ]; then
		exit 0
	fi
	exit 1
}

if [ "${1:-}" = --self-test ]; then
	cyberdeck_nv_check_key "${KEY}" || exit 1
	grep -q 'nvidia-kernel-73' "${ROOT}/.github/workflows/nvidia-kernel.yml"
	grep -q 'linux-headers-amd64' "$0"
	grep -q 'nvidia-kernel-open-dkms' "$0"
	grep -q 'dkms build -m' "$0"
	grep -q "grep -q 'installed'" "$0"
	if grep -q '^dkms autoinstall' "$0"; then
		echo "dkms autoinstall without -k builds for the runner kernel" >&2
		exit 1
	fi
	echo "nvidia kernel feasibility self-test passed"
	exit 0
fi

: > "${LOG}"
if [ "$(id -u)" -ne 0 ]; then
	note "SKIP nvidia-kernel-73: needs root. Not a pass."
	exit 2
fi
if [ "${GITHUB_ACTIONS:-}" != true ] && [ "${CYBERDECK_NVIDIA_KERNEL_TEST:-}" != 1 ]; then
	note "SKIP nvidia-kernel-73: set CYBERDECK_NVIDIA_KERNEL_TEST=1 to run it. Not a pass."
	exit 2
fi

set -e
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y ca-certificates curl gnupg dkms build-essential
printf '%s\n' 'deb http://deb.debian.org/debian trixie-backports main' \
	> /etc/apt/sources.list.d/trixie-backports.list
cyberdeck_nv_install_key "${KEY}" /usr/share/keyrings/cuda-archive-keyring.gpg
cyberdeck_nv_write_repo /etc/apt/sources.list.d/cuda-debian13-x86_64.list /usr/share/keyrings/cuda-archive-keyring.gpg
apt-get update
apt-get install -y -t trixie-backports linux-headers-amd64
# The container's uname -r is the CI runner's kernel, which has no headers
# here. Build for the backports kernel whose headers were just installed.
kver=$(ls -1 /usr/src | sed -n 's/^linux-headers-\(.*-amd64\)$/\1/p' | sort -V | tail -n 1)
note "headers: $(dpkg-query -W -f '${Package} ${Version}\n' 'linux-headers-*' || true)"
if [ -z "${kver}" ]; then
	note "no amd64 kernel headers found under /usr/src"
	finish FAIL
fi
note "kernel: ${kver}"
set +e
cyberdeck_nv_apt_install >> "${LOG}" 2>&1
apt_rc=$?
dkms_rc=0
for mod in $(dkms status 2>/dev/null | awk -F'[,/: ]+' '/nvidia/ {print $1 "/" $2}' | sort -u); do
	note "dkms build+install ${mod} for ${kver}"
	dkms build -m "${mod%%/*}" -v "${mod#*/}" -k "${kver}" >> "${LOG}" 2>&1 || dkms_rc=1
	dkms install -m "${mod%%/*}" -v "${mod#*/}" -k "${kver}" >> "${LOG}" 2>&1 || dkms_rc=1
done
dkms status >> "${LOG}" 2>&1
set -e
note "apt_rc=${apt_rc} dkms_rc=${dkms_rc}"
if [ "${apt_rc}" -ne 0 ] || [ "${dkms_rc}" -ne 0 ]; then
	finish FAIL
fi
# "added" or "built" is not a pass. The module must be installed for kver.
if ! dkms status -k "${kver}" 2>/dev/null | grep "${CYBERDECK_NVIDIA_VERSION}" | grep -q 'installed'; then
	note "dkms status has no installed ${CYBERDECK_NVIDIA_VERSION} for ${kver}"
	finish FAIL
fi
for ko in nvidia nvidia-modeset nvidia-drm nvidia-uvm; do
	if ! find "/lib/modules/${kver}" -name "${ko}.ko*" | grep -q .; then
		note "missing ${ko}.ko for ${kver}"
		finish FAIL
	fi
done
finish PASS
