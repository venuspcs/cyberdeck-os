#!/bin/sh
# RC1.2: the Calamares installer has no Extras / optional-packages page.
# Extras install only from the desktop "Install Extras" app. This fails if
# any packagechooser page, netinstall page, or extras job comes back.
#
# usage: check-calamares-no-extras.sh --source | --self-test | ROOT
#   --source     check installer/calamares in this repo
#   ROOT         check ROOT/etc/calamares and ROOT/usr/lib/calamares/modules
#                (live-build includes tree, a chroot, or an unpacked squashfs)
set -eu

root_dir() {
	CDPATH= cd -- "$(dirname "$0")/.." && pwd
}

# check_tree SETTINGS MODULES_DIR EXTRA_MODULES_DIR LABEL
check_tree() {
	settings=$1
	mods=$2
	extra=$3
	label=$4
	fail=0
	bad() {
		echo "calamares no-extras (${label}): $*" >&2
		fail=1
	}
	[ -f "${settings}" ] || { echo "missing ${settings}" >&2; return 1; }
	[ -d "${mods}" ] || { echo "missing ${mods}" >&2; return 1; }

	# Strip comments so a note that mentions a module does not trip the check.
	active=$(sed 's/#.*$//' "${settings}")
	if printf '%s\n' "${active}" | grep -E -q 'packagechooser|netinstall|cyberdeckextras|cyberdeck-installer-extras'; then
		bad "settings.conf still lists an extras module: $(printf '%s\n' "${active}" | grep -E -o 'packagechooser[@A-Za-z0-9_-]*|netinstall[@A-Za-z0-9_-]*|cyberdeckextras|cyberdeck-installer-extras' | sort -u | tr '\n' ' ')"
	fi
	for f in "${mods}"/packagechooser*.conf; do
		[ -e "${f}" ] && bad "extras page config is still present: $(basename "${f}")"
	done
	[ -e "${mods}/cyberdeckextras" ] && bad "cyberdeckextras module is still present in ${mods}"
	[ -e "${extra}/cyberdeckextras" ] && bad "cyberdeckextras module is still present in ${extra}"
	if [ -f "${mods}/shellprocess.conf" ] && sed 's/#.*$//' "${mods}/shellprocess.conf" | grep -q 'installer-extras'; then
		bad "shellprocess.conf still runs the installer extras step"
	fi
	# The flow must otherwise be intact: the pages and jobs that install the OS.
	for need in welcome locale keyboard partition users summary mount unpackfs bootloader packages initramfs shellprocess shellprocess@apt umount finished; do
		if ! printf '%s\n' "${active}" | grep -q "^[[:space:]]*-[[:space:]]*${need}[[:space:]]*$"; then
			bad "sequence lost ${need}"
		fi
	done
	return "${fail}"
}

self_test() {
	repo=$(root_dir)
	src=${repo}/installer/calamares
	check_tree "${src}/settings.conf" "${src}/modules" "${src}/modules" source
	tmp=$(mktemp -d)
	trap 'rm -rf "${tmp}"' EXIT
	mk() {
		rm -rf "${tmp}/t"
		mkdir -p "${tmp}/t/modules"
		cp "${src}/settings.conf" "${tmp}/t/settings.conf"
		cp "${src}/modules/"*.conf "${tmp}/t/modules/"
	}
	expect_fail() {
		if check_tree "${tmp}/t/settings.conf" "${tmp}/t/modules" "${tmp}/t/modules" "self-test: $1" 2>/dev/null; then
			echo "self-test: '$1' was accepted" >&2
			exit 1
		fi
	}
	mk
	sed 's/^  - users$/  - users\n  - packagechooser/' "${tmp}/t/settings.conf" > "${tmp}/t/s2" && mv "${tmp}/t/s2" "${tmp}/t/settings.conf"
	expect_fail "packagechooser page in the sequence"
	mk
	printf 'mode: optionalmultiple\n' > "${tmp}/t/modules/packagechooser.conf"
	expect_fail "packagechooser.conf present"
	mk
	mkdir "${tmp}/t/modules/cyberdeckextras"
	expect_fail "cyberdeckextras module present"
	mk
	sed 's/^  - packages$/  - packages\n  - cyberdeckextras/' "${tmp}/t/settings.conf" > "${tmp}/t/s2" && mv "${tmp}/t/s2" "${tmp}/t/settings.conf"
	expect_fail "cyberdeckextras job in the sequence"
	mk
	printf '%s\n' '  - /usr/bin/cyberdeck-installer-extras apply' >> "${tmp}/t/modules/shellprocess.conf"
	expect_fail "shellprocess runs installer extras"
	mk
	sed '/^  - summary$/d' "${tmp}/t/settings.conf" > "${tmp}/t/s2" && mv "${tmp}/t/s2" "${tmp}/t/settings.conf"
	expect_fail "installer flow lost summary"
	echo "calamares no-extras self-test passed"
}

case "${1:-}" in
	--self-test)
		self_test
		;;
	--source)
		repo=$(root_dir)
		check_tree "${repo}/installer/calamares/settings.conf" "${repo}/installer/calamares/modules" "${repo}/installer/calamares/modules" source
		echo "calamares no-extras check passed (source)"
		;;
	"")
		echo "usage: check-calamares-no-extras.sh --source|--self-test|ROOT" >&2
		exit 2
		;;
	*)
		check_tree "$1/etc/calamares/settings.conf" "$1/etc/calamares/modules" "$1/usr/lib/calamares/modules" "$1"
		echo "calamares no-extras check passed ($1)"
		;;
esac
