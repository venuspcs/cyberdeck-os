#!/bin/sh
# The shipped KDE session file must exclude conky. A normal HUD window is
# saved at logout and restored beside the autostart HUD unless it is listed.
set -eu

root=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)

# 0 when token is one comma- or colon-separated excludeApps entry.
has_token() {
	value=$1
	token=$2
	oldifs=$IFS
	IFS=',:'
	set -f
	# Intentional split on the separators above.
	# shellcheck disable=SC2086
	for part in $value; do
		part=$(printf '%s' "$part" | tr -d '[:space:]')
		if [ "$part" = "$token" ]; then
			IFS=$oldifs
			set +f
			return 0
		fi
	done
	IFS=$oldifs
	set +f
	return 1
}

# Print the [General] excludeApps value, or fail.
general_exclude() {
	file=$1
	awk '
		/^\[/ {
			section = ($0 == "[General]")
			next
		}
		section && /^[Ee]xclude[Aa]pps[[:space:]]*=/ {
			sub(/^[^=]*=[[:space:]]*/, "")
			value = $0
		}
		END {
			if (value == "") exit 1
			print value
		}
	' "$file"
}

check_file() {
	file=$1
	value=$(general_exclude "$file") || return 1
	has_token "$value" conky
}

if [ "${1:-}" = "--self-test" ]; then
	tmp=$(mktemp -d)
	trap 'rm -rf "$tmp"' EXIT
	printf '%s\n' '[General]' 'excludeApps=spectacle, conky' > "${tmp}/ok"
	check_file "${tmp}/ok"
	printf '%s\n' '[General]' 'loginMode=emptySession' 'excludeApps=conky,cyberdeck-conky-session,spectacle' > "${tmp}/full"
	check_file "${tmp}/full"
	printf '%s\n' '[General]' 'excludeApps=conky:spectacle' > "${tmp}/colon"
	check_file "${tmp}/colon"
	printf '%s\n' '[Other]' 'excludeApps=conky' '[General]' 'loginMode=emptySession' > "${tmp}/wrong-section"
	if check_file "${tmp}/wrong-section"; then
		echo "ksmserverrc self-test accepted excludeApps outside [General]" >&2
		exit 1
	fi
	printf '%s\n' '[General]' 'excludeApps=cyberdeck-conky-session' > "${tmp}/substring"
	if check_file "${tmp}/substring"; then
		echo "ksmserverrc self-test treated a longer name as conky" >&2
		exit 1
	fi
	printf '%s\n' '[General]' 'excludeApps=' > "${tmp}/empty"
	if check_file "${tmp}/empty"; then
		echo "ksmserverrc self-test accepted an empty excludeApps" >&2
		exit 1
	fi
	echo "ksmserverrc self-test passed"
	exit 0
fi

shipped="${root}/branding/image/ksmserverrc"
if ! check_file "${shipped}"; then
	echo "ksmserverrc: ${shipped} [General] excludeApps does not list conky" >&2
	exit 1
fi
config="${root}/build/amd64/auto/config"
if ! grep -q 'branding/image/ksmserverrc" config/includes.chroot_after_packages/etc/xdg/ksmserverrc' "${config}"; then
	echo "ksmserverrc: auto/config does not install /etc/xdg/ksmserverrc with the Conky autostart" >&2
	exit 1
fi
if ! grep -q 'install -m 0644 "$B/ksmserverrc" /etc/xdg/ksmserverrc' "${root}/installer/cyberdeck-apply-image"; then
	echo "ksmserverrc: cyberdeck-apply-image does not install /etc/xdg/ksmserverrc" >&2
	exit 1
fi
echo "PASS ksmserverrc excludes conky"
