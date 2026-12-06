#!/bin/sh
# Every module@id in the Calamares sequence needs its own entry in the
# settings.conf "instances:" section, and each entry needs its own config file.
# Without an entry, Calamares falls back to <module>.conf, so every
# packagechooser@x page showed the Artex/Nomad list (RC1 bug).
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

# labels.step of one packagechooser conf; empty if none.
step_label() {
	awk '
		/^labels:[[:space:]]*$/ { inl = 1; next }
		inl && /^[^[:space:]]/ { inl = 0 }
		inl && /^[[:space:]]+step:/ {
			sub(/^[[:space:]]+step:[[:space:]]*/, "")
			gsub(/^"|"[[:space:]]*$/, "")
			print
			exit
		}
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

	# 4. each packagechooser page has its own sidebar label
	: > "${steps}"
	{
		while read -r entry; do
			case "${entry}" in
				packagechooser) echo "packagechooser.conf" ;;
			esac
		done < "${seq}"
		awk '$1 == "packagechooser" { print $3 }' "${inst}"
	} | sort -u | while read -r conf; do
		[ -f "${mods}/${conf}" ] || continue
		s=$(step_label "${mods}/${conf}")
		printf '%s\t%s\n' "${s}" "${conf}"
	done > "${steps}"
	while IFS="$(printf '\t')" read -r s conf; do
		[ -n "${conf}" ] || continue
		if [ -z "${s}" ]; then
			bad "${conf} has no labels.step, so its sidebar entry is the generic one"
		fi
	done < "${steps}"
	dup=$(awk -F '\t' '$1 != "" { print $1 }' "${steps}" | sort | uniq -d)
	if [ -n "${dup}" ]; then
		bad "sidebar labels used by more than one page: $(echo "${dup}" | tr '\n' ';')"
	fi
	if awk -F '\t' '$1 == "Extras" { f = 1 } END { exit !f }' "${steps}"; then
		bad "a page is labelled just Extras; give every page its own sidebar label"
	fi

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
	sed 's/packagechooser@ham.conf/packagechooser@gamer.conf/' "${tmp}/t/settings.conf" > "${tmp}/t/s2" && mv "${tmp}/t/s2" "${tmp}/t/settings.conf"
	expect_fail "shared config"
	# config file missing
	mk
	rm "${tmp}/t/modules/packagechooser@ham.conf"
	expect_fail "missing config"
	# duplicate file content
	mk
	cp "${tmp}/t/modules/packagechooser@gamer.conf" "${tmp}/t/modules/packagechooser@ham.conf"
	expect_fail "identical config content"
	# two pages with the generic label
	mk
	sed 's/step: "Ham Radio"/step: "Gamer"/' "${tmp}/t/modules/packagechooser@ham.conf" > "${tmp}/t/m2" && mv "${tmp}/t/m2" "${tmp}/t/modules/packagechooser@ham.conf"
	expect_fail "two pages with one label"
	# a generic label
	mk
	sed 's/step: "Ham Radio"/step: "Extras"/' "${tmp}/t/modules/packagechooser@ham.conf" > "${tmp}/t/m2" && mv "${tmp}/t/m2" "${tmp}/t/modules/packagechooser@ham.conf"
	expect_fail "generic Extras label"
	# instance pointing at the default config
	mk
	sed 's/packagechooser@ham.conf/packagechooser.conf/' "${tmp}/t/settings.conf" > "${tmp}/t/s2" && mv "${tmp}/t/s2" "${tmp}/t/settings.conf"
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
