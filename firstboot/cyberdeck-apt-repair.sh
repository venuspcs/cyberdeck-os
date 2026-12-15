#!/bin/sh
# Shared apt/dpkg preparation and repair (RC1.2). Sourced by cyberdeck-extras-install,
# cyberdeck-extras and the RC1.1 -> RC1.2 upgrade script. POSIX sh.
# CYBERDECK_APT_ROOT lets a test (or a chroot-less run) work on a directory tree.
#
# Why: the rc1.1 Install Extras runs on both test machines failed because
#  - a stale file:/run/live/medium apt source made `apt-get update` exit 100, and the
#    extras scripts run under `set -e` (nodejs, ghidra) so they stopped;
#  - the first-boot extras service and the GUI ran apt at the same time (lock errors);
#  - /usr/share/man/man1 was missing (openjdk-21 postinst, Lite);
#  - update-desktop-database was missing (balena-etcher postinst, Lite).

cyberdeck_apt_root() { printf '%s' "${CYBERDECK_APT_ROOT:-}"; }

# Remove every apt source that points at the live medium.
cyberdeck_strip_live_source() {
	_r=$(cyberdeck_apt_root)
	_changed=0
	for _f in "${_r}/etc/apt/sources.list" "${_r}"/etc/apt/sources.list.d/*; do
		[ -f "${_f}" ] || continue
		grep -q '/run/live/medium' "${_f}" || continue
		case "${_f}" in
			*/sources.list)
				grep -v '/run/live/medium' "${_f}" > "${_f}.cyberdeck-tmp" || true
				mv "${_f}.cyberdeck-tmp" "${_f}"
				;;
			*)
				# a .list or deb822 .sources file that only exists for the live medium
				rm -f "${_f}"
				;;
		esac
		_changed=1
		echo "removed the live-medium apt source from ${_f}"
	done
	return 0
}

# dpkg postinsts (openjdk, etc.) write into man1..man8 and fail without them.
# The Lite image strips man pages but must keep the directories.
cyberdeck_ensure_man_dirs() {
	_r=$(cyberdeck_apt_root)
	for _n in 1 2 3 4 5 6 7 8; do
		mkdir -p "${_r}/usr/share/man/man${_n}"
	done
	return 0
}

# apt waits up to 10 minutes for the dpkg lock instead of failing at once.
cyberdeck_apt_lock_timeout() {
	_r=$(cyberdeck_apt_root)
	mkdir -p "${_r}/etc/apt/apt.conf.d"
	printf '%s\n' 'DPkg::Lock::Timeout "600";' > "${_r}/etc/apt/apt.conf.d/90cyberdeck-lock-timeout"
	return 0
}

# Wait until nobody else holds the apt or dpkg locks (up to $1 seconds, default 600).
cyberdeck_wait_apt() {
	[ -z "${CYBERDECK_APT_ROOT:-}" ] || return 0
	_max=${1:-600}
	_t=0
	command -v fuser >/dev/null 2>&1 || return 0
	while fuser /var/lib/dpkg/lock-frontend /var/lib/dpkg/lock /var/lib/apt/lists/lock >/dev/null 2>&1; do
		[ "${_t}" -ge "${_max}" ] && { echo "apt is still busy after ${_max}s; continuing"; return 0; }
		[ "${_t}" -eq 0 ] && echo "another apt or dpkg is running; waiting for it"
		sleep 5
		_t=$((_t + 5))
	done
	return 0
}

# desktop-file-utils provides update-desktop-database, needed by .deb postinsts (etcher).
cyberdeck_ensure_desktop_file_utils() {
	[ -z "${CYBERDECK_APT_ROOT:-}" ] || return 0
	command -v update-desktop-database >/dev/null 2>&1 && return 0
	echo "installing desktop-file-utils (update-desktop-database was missing)"
	apt-get install -y desktop-file-utils || echo "desktop-file-utils did not install; some .deb installs may fail"
	return 0
}

# Everything that must be true before apt is used. Safe to run many times.
cyberdeck_apt_prepare() {
	cyberdeck_strip_live_source
	cyberdeck_ensure_man_dirs
	cyberdeck_apt_lock_timeout
	cyberdeck_wait_apt 600
	return 0
}

# After apt work: finish half-configured packages and fix dependencies.
cyberdeck_apt_finish() {
	[ -z "${CYBERDECK_APT_ROOT:-}" ] || return 0
	cyberdeck_wait_apt 600
	dpkg --configure -a || echo "dpkg --configure -a reported a problem"
	apt-get -f install -y || echo "apt-get -f install reported a problem"
	return 0
}
