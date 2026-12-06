#!/bin/sh
# Every module@id in the Calamares sequence needs its own entry in the
# settings.conf "instances:" section, and each entry needs its own config file.
# Without an entry, Calamares falls back to <module>.conf (the RC1 Extras
# page bug). RC1.2 removed the Extras pages; only shellprocess@apt is left.
#
# usage: check-calamares-instances.sh --source | --self-test | ROOT
#   --source     check installer/calamares in this repo
#   ROOT         check ROOT/etc/calamares (live-build includes tree, a chroot,
#                or an unpacked squashfs)
set -eu

root_dir() {
	CDPATH= cd -- "$(dirname "$0")/.." && pwd
}

# One "module id config" line per entry in the instances: section.
list_instances() {
	awk '
		function flush() { if (id != "" || module != "" || config != "") print module, id, config; id = ""; module = ""; config = "" }
		/^instances:[[:space:]]*$/ { inblock = 1; next }
		inblock && /^(---|[A-Za-z_-]+:)/ { flush(); inblock = 0 }
		inblock && /^[[:space:]]*-[[:space:]]+id:/ { flush(); id = $3; next }
		inblock && /^[[:space:]]*id:/ { id = $2; next }
		inblock && /^[[:space:]]*module:/ { module = $2; next }
		inblock && /^[[:space:]]*config:/ { config = $2; next }
		END { flush() }
	' "$1" | sed 's/"//g'
}

# Every entry of the sequence, one per line (show and exec lists).
list_sequence() {
	awk '
		/^sequence:[[:space:]]*$/ { inseq = 1; next }
		inseq && /^[A-Za-z_-]+:/ { inseq = 0 }
		inseq && /^[[:space:]]+-[[:space:]]+[A-Za-z0-9_@.-]+[[:space:]]*$/ { print $2 }
	' "$1"
}

# check_tree SETTINGS MODULES_DIR LABEL
check_tree() {
	settings=$1
	mods=$2
	label=$3
	fail=0
	bad() {
		echo "calamares instances (${label}): $*" >&2
		fail=1
	}
	[ -f "${settings}" ] || { echo "missing ${settings}" >&2; return 1; }
	[ -d "${mods}" ] || { echo "missing ${mods}" >&2; return 1; }

	inst=$(mktemp)
	seq=$(mktemp)
	cfgs=$(mktemp)
	steps=$(mktemp)
	list_instances "${settings}" > "${inst}"
	list_sequence "${settings}" | sort -u > "${seq}"

	# 1. instance entries are complete and unique
	while read -r module id config; do
		[ -n "${module}${id}${config}" ] || continue
		if [ -z "${module}" ] || [ -z "${id}" ] || [ -z "${config}" ]; then
			bad "incomplete instances entry (module='${module}' id='${id}' config='${config}')"
			continue
		fi
		if [ "${config}" = "${module}.conf" ]; then
			bad "instance ${module}@${id} uses ${config}, the default config of ${module}"
		fi
		if [ ! -f "${mods}/${config}" ]; then
			bad "instance ${module}@${id} config ${config} does not exist in ${mods}"
		fi
		printf '%s\n' "${config}" >> "${cfgs}"
	done < "${inst}"
	dup=$(sort "${cfgs}" | uniq -d)
	if [ -n "${dup}" ]; then
		bad "two instances share one config file: $(echo "${dup}" | tr '\n' ' ')"
	fi
	dup=$(awk 'NF >= 2 { print $1 "@" $2 }' "${inst}" | sort | uniq -d)
	if [ -n "${dup}" ]; then
		bad "duplicate instance id: $(echo "${dup}" | tr '\n' ' ')"
	fi

	# 2. every module@id in the sequence has an instances entry
	while read -r entry; do
		case "${entry}" in
			*@*)
				module=${entry%@*}
				id=${entry#*@}
				if ! awk -v m="${module}" -v i="${id}" '$1 == m && $2 == i { f = 1 } END { exit !f }' "${inst}"; then
					bad "${entry} is in the sequence but not in instances: (Calamares would load ${module}.conf)"
				fi
				;;
		esac
	done < "${seq}"

	# 3. no two config files in the tree have identical content
	( cd "${mods}" && for f in *.conf; do [ -f "$f" ] && sha256sum "$f"; done ) | sort > "${steps}.sums"
	dup=$(awk '{ print $1 }' "${steps}.sums" | uniq -d)
	for h in ${dup}; do
		bad "identical config content: $(grep "^${h}" "${steps}.sums" | awk '{ print $2 }' | tr '\n' ' ')"
	done

	rm -f "${inst}" "${seq}" "${cfgs}" "${steps}" "${steps}.sums"
	return "${fail}"
}

self_test() {
	repo=$(root_dir)
	check_tree "${repo}/installer/calamares/settings.conf" "${repo}/installer/calamares/modules" source
	tmp=$(mktemp -d)
	trap 'rm -rf "${tmp}"' EXIT
	mk() {
		rm -rf "${tmp}/t"
		mkdir -p "${tmp}/t/modules"
		cp "${repo}/installer/calamares/settings.conf" "${tmp}/t/settings.conf"
		cp "${repo}/installer/calamares/modules/"*.conf "${tmp}/t/modules/"
	}
	expect_fail() {
		if check_tree "${tmp}/t/settings.conf" "${tmp}/t/modules" "self-test: $1" 2>/dev/null; then
			echo "self-test: '$1' was accepted" >&2
			exit 1
		fi
	}
	# the RC1 bug: no instances section at all
	mk
	awk '/^instances:/ { skip = 1; next } skip && /^[A-Za-z_-]+:|^$/ { skip = 0 } !skip { print }' \
		"${tmp}/t/settings.conf" > "${tmp}/t/s2" && mv "${tmp}/t/s2" "${tmp}/t/settings.conf"
	expect_fail "no instances section"
	# two instances on one config
	mk
	printf '%s\n' '- id: apt2' '  module: shellprocess' '  config: shellprocess@apt.conf' > "${tmp}/t/extra"
	awk '{ print } /config: shellprocess@apt.conf/ && !d { while ((getline l < "'"${tmp}"'/t/extra") > 0) print l; d = 1 }' \
		"${tmp}/t/settings.conf" > "${tmp}/t/s2" && mv "${tmp}/t/s2" "${tmp}/t/settings.conf"
	sed 's/^  - shellprocess@apt$/  - shellprocess@apt\n  - shellprocess@apt2/' "${tmp}/t/settings.conf" > "${tmp}/t/s2" && mv "${tmp}/t/s2" "${tmp}/t/settings.conf"
	expect_fail "shared config"
	# config file missing
	mk
	rm "${tmp}/t/modules/shellprocess@apt.conf"
	expect_fail "missing config"
	# instance pointing at the default config
	mk
	sed 's/shellprocess@apt.conf/shellprocess.conf/' "${tmp}/t/settings.conf" > "${tmp}/t/s2" && mv "${tmp}/t/s2" "${tmp}/t/settings.conf"
	expect_fail "instance uses default config"
	echo "calamares instances self-test passed"
}

case "${1:-}" in
	--self-test)
		self_test
		;;
	--source)
		repo=$(root_dir)
		check_tree "${repo}/installer/calamares/settings.conf" "${repo}/installer/calamares/modules" source
		echo "calamares instances check passed (source)"
		;;
	"")
		echo "usage: check-calamares-instances.sh --source|--self-test|ROOT" >&2
		exit 2
		;;
	*)
		check_tree "$1/etc/calamares/settings.conf" "$1/etc/calamares/modules" "$1"
		echo "calamares instances check passed ($1)"
		;;
esac
