#!/bin/sh
# cyberdeckextras must sit on a Calamares modules-search path.
# Calamares does not look in /etc/calamares/modules for Python modules.
# "local" is the directory that holds settings.conf.
set -eu

root_dir() {
	CDPATH= cd -- "$(dirname "$0")/.." && pwd
}

searched_paths() {
	settings=$1
	# modules-search: [ local, /usr/lib/calamares/modules ]
	line=$(grep -E '^modules-search:' "${settings}" || true)
	if [ -z "${line}" ]; then
		echo "settings has no modules-search line: ${settings}" >&2
		return 1
	fi
	printf '%s\n' "${line}" | tr -d '[]' | sed 's/^modules-search:[[:space:]]*//' | tr ',' '\n' | sed 's/^[[:space:]]*//;s/[[:space:]]*$//'
}

resolve_search() {
	settings=$1
	entry=$2
	case "${entry}" in
		local)
			dirname "${settings}"
			;;
		/*)
			printf '%s\n' "${entry}"
			;;
		*)
			echo "unknown modules-search entry: ${entry}" >&2
			return 1
			;;
	esac
}

# Fail unless ROOT/cyberdeckextras/module.desc exists under a searched path.
# ROOT is a filesystem root (the live-build includes tree or a chroot).
check_root() {
	fs=$1
	settings="${fs}/etc/calamares/settings.conf"
	if [ ! -f "${settings}" ]; then
		echo "missing ${settings}" >&2
		return 1
	fi
	found=""
	while IFS= read -r entry; do
		[ -n "${entry}" ] || continue
		base=$(resolve_search "${settings}" "${entry}")
		# settings lives under fs; local is already an absolute path inside fs
		# when settings is ${fs}/etc/calamares/settings.conf. Strip the fs prefix
		# only when the resolved path is still relative to the host.
		case "${base}" in
			"${fs}"/*) dir=${base} ;;
			/*) dir=${fs}${base} ;;
			*) dir=${base} ;;
		esac
		if [ -f "${dir}/cyberdeckextras/module.desc" ]; then
			found=${dir}/cyberdeckextras
			break
		fi
	done <<EOF
$(searched_paths "${settings}")
EOF
	if [ -z "${found}" ]; then
		echo "cyberdeckextras is not under a Calamares modules-search path in ${fs}" >&2
		echo "modules-search from ${settings}:" >&2
		searched_paths "${settings}" >&2 || true
		return 1
	fi
	echo "cyberdeckextras module: ${found}"
}

# The image config must copy the module onto a searched path, not only
# into /etc/calamares/modules (which Calamares does not search).
check_source() {
	repo=$(root_dir)
	settings="${repo}/installer/calamares/settings.conf"
	config="${repo}/build/amd64/auto/config"
	dest=""
	# The last cp of main.py is the install location.
	while IFS= read -r line; do
		case "${line}" in
			*cyberdeckextras/main.py*) dest=${line} ;;
		esac
	done < "${config}"
	if [ -z "${dest}" ]; then
		echo "auto/config does not install cyberdeckextras/main.py" >&2
		return 1
	fi
	ok=0
	while IFS= read -r entry; do
		[ -n "${entry}" ] || continue
		base=$(resolve_search "${settings}" "${entry}")
		# auto/config paths look like config/includes.../usr/lib/calamares/modules/...
		rel=${base#/}
		case "${dest}" in
			*"/${rel}/cyberdeckextras/main.py"*) ok=1 ;;
		esac
	done <<EOF
$(searched_paths "${settings}")
EOF
	if [ "${ok}" -ne 1 ]; then
		echo "auto/config installs cyberdeckextras off the modules-search path:" >&2
		echo "${dest}" >&2
		return 1
	fi
	case "${dest}" in
		*etc/calamares/modules/cyberdeckextras/main.py*)
			echo "auto/config still installs cyberdeckextras under /etc/calamares/modules" >&2
			return 1
			;;
	esac
	echo "auto/config installs cyberdeckextras on a searched path"
}

if [ "${1:-}" = "--self-test" ]; then
	repo=$(root_dir)
	check_source
	tmp=$(mktemp -d)
	mkdir -p "${tmp}/etc/calamares" "${tmp}/usr/lib/calamares/modules/cyberdeckextras" \
		"${tmp}/etc/calamares/modules/cyberdeckextras"
	cp "${repo}/installer/calamares/settings.conf" "${tmp}/etc/calamares/settings.conf"
	printf '%s\n' 'name: wrong' > "${tmp}/etc/calamares/modules/cyberdeckextras/module.desc"
	if check_root "${tmp}"; then
		echo "a module under /etc/calamares/modules was accepted" >&2
		rm -rf "${tmp}"
		exit 1
	fi
	cp "${repo}/installer/calamares/modules/cyberdeckextras/module.desc" \
		"${tmp}/usr/lib/calamares/modules/cyberdeckextras/module.desc"
	check_root "${tmp}"
	rm -rf "${tmp}"
	echo "calamares extras path check passed"
	exit 0
fi

if [ "${1:-}" = "--source" ]; then
	check_source
	exit 0
fi

if [ $# -ne 1 ]; then
	echo "usage: check-calamares-extras-path.sh ROOT|--source|--self-test" >&2
	exit 2
fi
check_root "$1"
