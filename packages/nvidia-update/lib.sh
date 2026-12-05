#!/bin/sh
# shellcheck disable=SC2034
# Shared helpers for the NVIDIA updater. Sourcing this file changes nothing.
# Secure Boot: proceed when it is off, or when a DKMS MOK is already enrolled.
# When Secure Boot is on and no MOK is enrolled, a terminal can enroll one.
# Anything else refuses before packages change.

cyberdeck_nv_secure_boot_action() {
	sb=${1:-unknown}
	enrolled=${2:-no}
	tty=${3:-no}
	case "${sb}" in
		enabled)
			if [ "${enrolled}" = yes ]; then
				nv_action=proceed
			elif [ "${tty}" = yes ]; then
				nv_action=enroll
			else
				nv_action=refuse
			fi
			;;
		disabled|unknown)
			nv_action=proceed
			;;
		*)
			nv_action=refuse
			;;
	esac
}

cyberdeck_nv_load_env() {
	env_file=${1:-}
	if [ -z "${env_file}" ]; then
		for cand in \
			/usr/lib/cyberdeck/nvidia-driver.env \
			"$(CDPATH='' cd -- "$(dirname "$0")" && pwd)/nvidia-driver.env"
		do
			if [ -f "${cand}" ]; then
				env_file=${cand}
				break
			fi
		done
	fi
	if [ -z "${env_file}" ] || [ ! -f "${env_file}" ]; then
		echo "nvidia-driver.env is missing" >&2
		return 1
	fi
	# shellcheck disable=SC1090
	. "${env_file}"
	nv_env_file=${env_file}
	return 0
}

cyberdeck_nv_repo_line() {
	printf 'deb [signed-by=%s] %s /\n' \
		"${1:-/usr/share/keyrings/cuda-archive-keyring.gpg}" \
		"${CYBERDECK_NVIDIA_REPO}"
}

# The pin package writes /etc/apt/preferences.d. Apt chooses versions
# before that file exists, so the pin has to be installed on its own
# first. Otherwise the newest branch (620) is selected, and its
# nvidia-driver package conflicts with nvidia-suspend-common.
# Branch 595's nvidia-driver also replaces nvidia-suspend-common and
# ships nvidia-suspend.service itself, so that package is not installed.
cyberdeck_nv_pin_package() {
	printf '%s\n' nvidia-driver-pinning-595
}

# Explicit open modules. nvidia-driver's dependency list prefers the
# proprietary dkms package when neither is named, so the open package
# has to be requested itself. Ampere (and newer) should use it.
cyberdeck_nv_packages() {
	cat <<'EOF'
nvidia-kernel-open-dkms
nvidia-open
libnvidia-egl-wayland1
libnvidia-egl-gbm1
libnvidia-allocator1
EOF
}

cyberdeck_nv_apt_install() {
	apt-get install -y "$(cyberdeck_nv_pin_package)"
	# shellcheck disable=SC2046
	apt-get install -y $(cyberdeck_nv_packages) "$@"
}

cyberdeck_nv_check_key() {
	key=$1
	want=${CYBERDECK_NVIDIA_KEY_SHA256:-}
	if [ -z "${want}" ] || [ ! -f "${key}" ]; then
		echo "CUDA keyring is missing" >&2
		return 1
	fi
	got=$(sha256sum "${key}" | awk '{ print $1 }')
	if [ "${got}" != "${want}" ]; then
		echo "CUDA keyring sha256 is ${got}, want ${want}" >&2
		return 1
	fi
	return 0
}

cyberdeck_nv_install_key() {
	src=$1
	dest=${2:-/usr/share/keyrings/cuda-archive-keyring.gpg}
	cyberdeck_nv_check_key "${src}" || return 1
	mkdir -p "$(dirname "${dest}")"
	install -m 0644 "${src}" "${dest}"
	nv_key_installed=${dest}
	return 0
}

cyberdeck_nv_write_repo() {
	list=${1:-/etc/apt/sources.list.d/cuda-debian13-x86_64.list}
	key=${2:-/usr/share/keyrings/cuda-archive-keyring.gpg}
	mkdir -p "$(dirname "${list}")"
	cyberdeck_nv_repo_line "${key}" > "${list}"
	chmod 0644 "${list}"
	nv_repo_list=${list}
	return 0
}
