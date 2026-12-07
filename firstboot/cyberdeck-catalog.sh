#!/bin/sh
# Shared reader for branding/image/extras-catalog.txt.
# Columns, tab-separated, header comments allowed:
#   category package label method source size license url description requires status section
# A line with no tab is the old "category package" form. method is existing
# and source is the package name, so those nine extras keep working.
# shellcheck shell=sh

cyberdeck_catalog_path() {
	if [ -n "${CYBERDECK_EXTRAS_CATALOG:-}" ]; then
		printf '%s\n' "${CYBERDECK_EXTRAS_CATALOG}"
		return 0
	fi
	if [ -f /usr/share/cyberdeck/extras-catalog.txt ]; then
		printf '%s\n' /usr/share/cyberdeck/extras-catalog.txt
		return 0
	fi
	here=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
	repo=$(CDPATH= cd -- "${here}/.." && pwd)
	if [ -f "${repo}/branding/image/extras-catalog.txt" ]; then
		printf '%s\n' "${repo}/branding/image/extras-catalog.txt"
		return 0
	fi
	return 1
}

# One row per line, fields separated by ASCII unit separator.
# category, package, label, method, source, size, license, url,
# description, requires, status, section
cyberdeck_catalog_load() {
	file=$(cyberdeck_catalog_path) || return 1
	[ -f "${file}" ] || return 1
	awk -F '\t' -v OFS='\037' '
		function emit(c, p, l, m, s, sz, lic, u, d, r, st, sec) {
			if (p == "") return
			if (l == "") l = p
			if (m == "") m = "existing"
			if (s == "") s = p
			print c, p, l, m, s, sz, lic, u, d, r, st, sec
		}
		/^[[:space:]]*($|#)/ { next }
		{
			if (index($0, "\t") == 0) {
				n = split($0, a, /[[:space:]]+/)
				if (n < 2) next
				emit(a[1], a[2], a[2], "existing", a[2], "", "", "", "", "", "", "")
				next
			}
			emit($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
		}
	' "${file}"
}

# Print one field for a package id. Fields:
# package label method source requires status section category description size
cyberdeck_catalog_field() {
	pkg=$1
	field=$2
	cyberdeck_catalog_load | awk -F '\037' -v pkg="${pkg}" -v field="${field}" '
		$2 == pkg {
			if (field == "category") print $1
			else if (field == "package") print $2
			else if (field == "label") print $3
			else if (field == "method") print $4
			else if (field == "source") print $5
			else if (field == "size") print $6
			else if (field == "license") print $7
			else if (field == "url") print $8
			else if (field == "description") print $9
			else if (field == "requires") print $10
			else if (field == "status") print $11
			else if (field == "section") print $12
			else exit 2
			found = 1
			exit 0
		}
		END { if (!found) exit 1 }
	'
}

# 0 when the extra is already on this computer (Install Extras shows "already installed", and
# on Full that is most of the Full-edition group). CYBERDECK_INSTALLED_LIST (a file with one
# package id per line) replaces the real checks so tests do not need a package database.
cyberdeck_catalog_installed() {
	_p=$1
	if [ -n "${CYBERDECK_INSTALLED_LIST:-}" ]; then
		grep -qx "${_p}" "${CYBERDECK_INSTALLED_LIST}" 2>/dev/null
		return
	fi
	_m=$(cyberdeck_catalog_field "${_p}" method 2>/dev/null) || return 1
	_s=$(cyberdeck_catalog_field "${_p}" source 2>/dev/null || true)
	_dpkg_all() {
		for _w in "$@"; do
			[ "$(dpkg-query -W -f='${Status}' "${_w}" 2>/dev/null)" = "install ok installed" ] || return 1
		done
		return 0
	}
	case "${_m}" in
		apt) _dpkg_all ${_s} ;;
		flatpak|aime-flatpak)
			command -v flatpak >/dev/null 2>&1 || return 1
			flatpak info --system "${_s}" >/dev/null 2>&1 || flatpak info --user "${_s}" >/dev/null 2>&1
			;;
		binary-deb)
			case "${_p}" in etcher) _dpkg_all balena-etcher ;; *) _dpkg_all "${_p}" ;; esac
			;;
		existing)
			case "${_p}" in
				nodejs) command -v node >/dev/null 2>&1 ;;
				ghidra) [ -d /opt/ghidra ] ;;
				artex) [ -x /usr/bin/cyberdeck-artex-open ] ;;
				ollama) [ -x /usr/bin/ollama ] ;;
				nomad) [ -f /var/lib/cyberdeck/nomad.done ] ;;
				*) _dpkg_all ${_s} ;;
			esac
			;;
		recipe)
			if command -v recipe_installed >/dev/null 2>&1; then
				recipe_installed "${_s}"
			else
				return 1
			fi
			;;
		*) return 1 ;;
	esac
}
