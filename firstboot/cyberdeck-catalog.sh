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

# ---- AIME updates (AIME 1.2.0) -------------------------------------------------------------
# AIME is the one extra that can be installed already and still be offered: when the installed
# AIME is older than the newest published aime-v* release, Install Extras shows it as
# "[Update available]" and does not skip it. Other apps keep the plain "already installed" skip.

# Newest published AIME release tag (e.g. aime-v1.2.0), or nothing when GitHub cannot be reached.
# Same picker as install_aime. Looked up once per run. CYBERDECK_AIME_LATEST_TAG overrides it (tests).
cyberdeck_aime_latest_tag() {
	if [ -n "${CYBERDECK_AIME_LATEST_TAG:-}" ]; then
		printf '%s\n' "${CYBERDECK_AIME_LATEST_TAG}"
		return 0
	fi
	[ -z "${_aime_latest_done:-}" ] || { printf '%s' "${_aime_latest_cache:-}"; [ -n "${_aime_latest_cache:-}" ]; return; }
	_aime_latest_done=1
	_aime_latest_cache=""
	command -v curl >/dev/null 2>&1 && command -v python3 >/dev/null 2>&1 || return 1
	_json=""
	for _page in 1 2 3; do
		_pj=$(curl -fsSL --connect-timeout 5 --max-time 15 -H 'Accept: application/vnd.github+json' \
			"https://api.github.com/repos/${AIME_REPO:-venuspcs/cyberdeck-os}/releases?per_page=100&page=${_page}" 2>/dev/null) || break
		_json="${_json}${_pj}"
		[ "$(printf '%s' "${_pj}" | python3 -c 'import json,sys; print(len(json.load(sys.stdin)))' 2>/dev/null || echo 0)" -ge 100 ] || break
	done
	[ -n "${_json}" ] || return 1
	_aime_latest_cache=$(printf '%s' "${_json}" | python3 -c '
import json, re, sys
text = sys.stdin.read()
dec = json.JSONDecoder()
rels, i = [], 0
while i < len(text):
    while i < len(text) and text[i].isspace():
        i += 1
    if i >= len(text):
        break
    try:
        page, i = dec.raw_decode(text, i)
    except ValueError:
        break
    rels.extend(page if isinstance(page, list) else [])
def assets(r):
    fp = any(a.get("name","").endswith(".flatpak") for a in r.get("assets",[]))
    sums = any(a.get("name")=="SHA256SUMS" for a in r.get("assets",[]))
    return fp and sums
def ok(r):
    return str(r.get("tag_name","")).startswith("aime-v") and not r.get("draft") and not r.get("prerelease") and assets(r)
def key(r):
    tag = r["tag_name"][len("aime-v"):]
    return (tuple(int(n) for n in re.findall(r"\d+", tag)), 1 if re.fullmatch(r"\d+(\.\d+)*", tag) else 0)
cand = [r for r in rels if ok(r)]
if cand:
    print(max(cand, key=key)["tag_name"])
' 2>/dev/null) || _aime_latest_cache=""
	printf '%s' "${_aime_latest_cache}"
	[ -n "${_aime_latest_cache}" ]
}

# Version string of the AIME app in one Flatpak scope ($1 system|user), empty when not there.
# As root, the user scope is the desktop user's own installation (PKEXEC_UID/SUDO_UID, else the
# first normal /home account), never root's.
cyberdeck_aime_flatpak_version() {
	command -v flatpak >/dev/null 2>&1 || return 0
	if [ "$1" = user ] && [ "$(id -u)" -eq 0 ]; then
		_u=${PKEXEC_UID:-${SUDO_UID:-}}
		if [ -z "${_u}" ] || [ "${_u}" = 0 ]; then
			_u=$(getent passwd | awk -F: '$3 >= 1000 && $3 < 60000 && $6 ~ /^\/home\// && $7 !~ /(nologin|false)$/ { print $3; exit }')
		fi
		[ -n "${_u}" ] || return 0
		_n=$(getent passwd "${_u}" 2>/dev/null | cut -d: -f1)
		_h=$(getent passwd "${_u}" 2>/dev/null | cut -d: -f6)
		[ -n "${_n}" ] && command -v runuser >/dev/null 2>&1 || return 0
		runuser -u "${_n}" -- env HOME="${_h}" flatpak info --user io.github.venuspcs.AIME 2>/dev/null
	else
		flatpak info "--$1" io.github.venuspcs.AIME 2>/dev/null
	fi | awk -F: '/^[[:space:]]*Version:/ { v=$2; gsub(/^[ \t]+|[ \t]+$/, "", v); print v; exit }'
}

# The installed AIME version, e.g. 1.0.10. Empty when AIME is not installed or its version is
# not known. The copy the desktop user runs counts: the per-user copy when there is one, else
# the system-wide copy. The recorded release tag (/var/lib/cyberdeck/aime-version) is used when
# the Flatpak itself reports no version.
cyberdeck_aime_installed_version() {
	_uv=$(cyberdeck_aime_flatpak_version user)
	_sv=$(cyberdeck_aime_flatpak_version system)
	_rec=$(cat "${CYBERDECK_STATE_DIR:-/var/lib/cyberdeck}/aime-version" 2>/dev/null | tr -d '[:space:]')
	_rec=${_rec#aime-v}
	if cyberdeck_aime_scope_present user; then
		[ -n "${_uv}" ] && printf '%s\n' "${_uv}" || printf '%s\n' "${_rec}"
	elif cyberdeck_aime_scope_present system; then
		[ -n "${_sv}" ] && printf '%s\n' "${_sv}" || printf '%s\n' "${_rec}"
	fi
}

cyberdeck_aime_scope_present() {
	command -v flatpak >/dev/null 2>&1 || return 1
	if [ "$1" = user ] && [ "$(id -u)" -eq 0 ]; then
		_u=${PKEXEC_UID:-${SUDO_UID:-}}
		if [ -z "${_u}" ] || [ "${_u}" = 0 ]; then
			_u=$(getent passwd | awk -F: '$3 >= 1000 && $3 < 60000 && $6 ~ /^\/home\// && $7 !~ /(nologin|false)$/ { print $3; exit }')
		fi
		[ -n "${_u}" ] || return 1
		_n=$(getent passwd "${_u}" 2>/dev/null | cut -d: -f1)
		_h=$(getent passwd "${_u}" 2>/dev/null | cut -d: -f6)
		[ -n "${_n}" ] && command -v runuser >/dev/null 2>&1 || return 1
		runuser -u "${_n}" -- env HOME="${_h}" flatpak info --user io.github.venuspcs.AIME >/dev/null 2>&1
	else
		flatpak info "--$1" io.github.venuspcs.AIME >/dev/null 2>&1
	fi
}

# 0 when AIME is installed and older than the newest published AIME release.
cyberdeck_aime_update_available() {
	cyberdeck_catalog_installed aime 2>/dev/null || return 1
	_inst=$(cyberdeck_aime_installed_version)
	if [ -z "${_inst}" ] && [ -n "${CYBERDECK_INSTALLED_LIST:-}" ]; then
		_inst=$(cat "${CYBERDECK_STATE_DIR:-/var/lib/cyberdeck}/aime-version" 2>/dev/null | tr -d '[:space:]')
		_inst=${_inst#aime-v}
	fi
	# Installed, version unknown: offer the update; install_aime checks the tag before replacing.
	[ -n "${_inst}" ] || return 0
	_latest=$(cyberdeck_aime_latest_tag) || return 1
	_latest=${_latest#aime-v}
	[ -n "${_latest}" ] || return 1
	[ "${_inst}" != "${_latest}" ] || return 1
	[ "$(printf '%s\n%s\n' "${_inst}" "${_latest}" | sort -V | tail -n 1)" = "${_latest}" ]
}
