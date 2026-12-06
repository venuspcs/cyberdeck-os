#!/bin/sh
# The installer pages, the catalog, and Install Extras share one list.
# Every packagechooser@ instance id is a catalog package id, every catalog
# row with a section is on exactly one page, and a planned row is not offered.
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
catalog="${root}/branding/image/extras-catalog.txt"
modules="${root}/installer/calamares/modules"
settings="${root}/installer/calamares/settings.conf"
main="${root}/installer/calamares/modules/cyberdeckextras/main.py"
fail=0
bad() {
	echo "installer pages: $*" >&2
	fail=1
}

if [ ! -f "${catalog}" ]; then
	echo "missing ${catalog}" >&2
	exit 1
fi

# shellcheck source=/dev/null
. "${root}/firstboot/cyberdeck-catalog.sh"
CYBERDECK_EXTRAS_CATALOG="${catalog}"
export CYBERDECK_EXTRAS_CATALOG

rows=$(mktemp)
cyberdeck_catalog_load > "${rows}"

# package id -> 1 if present
ids=$(mktemp)
awk -F '\037' 'NF { print $2 }' "${rows}" | sort -u > "${ids}"

offerable=$(mktemp)
awk -F '\037' '$12 != "" && $11 != "planned" && $11 != "disabled" && $4 != "disabled" { print $12 " " $2 }' "${rows}" | sort > "${offerable}"

planned=$(mktemp)
awk -F '\037' '$11 == "planned" || $11 == "disabled" || $4 == "disabled" { print $2 }' "${rows}" | sort -u > "${planned}"

seen=$(mktemp)
: > "${seen}"

for conf in "${modules}"/packagechooser@*.conf; do
	[ -f "${conf}" ] || continue
	base=$(basename "${conf}")
	section=${base#packagechooser@}
	section=${section%.conf}
	count=0
	while read -r id; do
		[ -n "${id}" ] || continue
		count=$((count + 1))
		if ! grep -qx "${id}" "${ids}"; then
			bad "${base} offers ${id}, which is not in the catalog"
		fi
		if grep -qx "${id}" "${planned}"; then
			bad "${base} offers planned or disabled id ${id}"
		fi
		printf '%s %s\n' "${section}" "${id}" >> "${seen}"
	done <<EOF
$(awk '/^[[:space:]]*- id:/{print $3}' "${conf}")
EOF
	if [ "${count}" -eq 0 ]; then
		bad "${base} has no items"
	fi
	if ! grep -q "\"packagechooser_${section}\"" "${main}"; then
		bad "main.py SECTION_KEYS is missing packagechooser_${section}"
	fi
done

while read -r section id; do
	[ -n "${id}" ] || continue
		n=$(awk -v id="${id}" -v section="${section}" '$1 == section && $2 == id { n++ } END { print n+0 }' "${seen}")
	if [ "${n}" -ne 1 ]; then
		bad "catalog id ${id} (section ${section}) is on ${n} installer pages, want 1"
	fi
done < "${offerable}"

# Every packagechooser entry in the first show: list has a conf file.
in_show=0
while read -r line; do
	case "${line}" in
		*"show:"*) in_show=1; continue ;;
	esac
	if [ "${in_show}" -eq 1 ]; then
		case "${line}" in
			"- exec:"*|"- show:"*) break ;;
		esac
	fi
	[ "${in_show}" -eq 1 ] || continue
	item=$(printf '%s\n' "${line}" | sed -n 's/^[[:space:]]*-[[:space:]]*//p')
	case "${item}" in
		packagechooser@*)
			if [ ! -f "${modules}/${item}.conf" ]; then
				bad "settings.conf lists ${item} but ${item}.conf is missing"
			fi
			;;
		packagechooser)
			if [ ! -f "${modules}/packagechooser.conf" ]; then
				bad "settings.conf lists packagechooser but the conf is missing"
			fi
			;;
	esac
done < "${settings}"

if ! grep -q 'Network extras are skipped' "${main}"; then
	bad "cyberdeckextras lost the offline guard"
fi
if ! grep -q 'return None' "${main}"; then
	bad "cyberdeckextras lost its never-fail return"
fi
if ! grep -q 'extras-pending' "${root}/firstboot/cyberdeck-extras"; then
	bad "first-boot extras does not retry extras-pending"
fi
if ! grep -q 'apps=' "${root}/firstboot/cyberdeck-installer-extras"; then
	bad "installer extras does not record apps="
fi

rm -f "${rows}" "${ids}" "${offerable}" "${planned}" "${seen}"
if [ "${fail}" -ne 0 ]; then
	exit 1
fi
echo "installer pages check passed"
