#!/bin/bash
# CI check: Lite is a smaller download, not a smaller feature set. Every package and app that
# the Full image has (package lists, first-boot extras, image-build hooks) must be either
# in the Lite base image or reachable from Lite's Install Extras catalog. On Full the same
# catalog entries show as already installed.
set -u
ROOT=$(CDPATH='' cd -- "$(dirname "$0")/.." && pwd)
P=${ROOT}/packages/amd64
CAT=${CYBERDECK_CATALOG:-${ROOT}/branding/image/extras-catalog.txt}
fail=0
bad() { echo "FAIL $*"; fail=1; }
ok() { echo "ok   $*"; }
names() { grep -v '^[[:space:]]*#' "$1" | grep -v '^[[:space:]]*$' | sed 's/[[:space:]]*$//'; }

# --- the package sets. Full builds use ci + full + alpha3; every profile uses boot.
names "${P}/lite.list.chroot" > /tmp/.lp.$$; names "${P}/boot.list.chroot" >> /tmp/.lp.$$
sort -u /tmp/.lp.$$ > /tmp/.lite.$$
{ names "${P}/ci.list.chroot"; names "${P}/full.list.chroot"; names "${P}/alpha3.list.chroot"; names "${P}/boot.list.chroot"; } | sort -u > /tmp/.full.$$
# words reachable through the catalog: apt sources, existing packages, ids
awk -F'\t' '/^#/ || NF < 4 { next } ($4 == "apt" || $4 == "existing") { n = split($5, a, " "); for (i = 1; i <= n; i++) print a[i] } { print $2 }' "${CAT}" | sort -u > /tmp/.cat.$$
names "${P}/full-system.list" | sort -u > /tmp/.sys.$$
trap 'rm -f /tmp/.lp.$$ /tmp/.lite.$$ /tmp/.full.$$ /tmp/.cat.$$ /tmp/.sys.$$' EXIT

missing=$(comm -23 /tmp/.full.$$ /tmp/.lite.$$ | comm -23 - /tmp/.cat.$$ | comm -23 - /tmp/.sys.$$ | tr '\n' ' ')
if [ -n "${missing}" ]; then bad "Full packages that Lite can neither have nor install through Install Extras: ${missing}"; else ok "every Full package is in the Lite base, in a Lite Install Extras entry, or listed in full-system.list"; fi
# the allowlist must not hide something that is already covered, and must only name Full packages
stale=$(comm -12 /tmp/.sys.$$ /tmp/.cat.$$ | tr '\n' ' '); [ -z "${stale}" ] && ok "full-system.list has no entry that the catalog already covers" || bad "full-system.list entries the catalog covers (remove them): ${stale}"
notfull=$(comm -23 /tmp/.sys.$$ /tmp/.full.$$ | tr '\n' ' '); [ -z "${notfull}" ] && ok "full-system.list only names Full packages" || bad "full-system.list names packages Full does not have: ${notfull}"

# --- apps that are not in a package list
req() { # description, pattern, file
	grep -q -- "$2" "$3" && ok "$1" || bad "$1 (pattern: $2 in ${3#"${ROOT}"/})"
}
inc() { # tag: reachable through the catalog
	awk -F'\t' -v t="$1" '/^#/ { next } $2 == t { f = 1 } $4 == "apt" || $4 == "existing" { n = split($5, a, " "); for (i = 1; i <= n; i++) if (a[i] == t) f = 1 } $4 == "flatpak" && $5 == t { f = 1 } END { exit !f }' "${CAT}"
}
# first-boot extras of the Full image: `for pkg in ...` and the system Flatpaks
fb=${ROOT}/firstboot/cyberdeck-extras
for pkg in $(sed -n 's/^for pkg in \(.*\); do$/\1/p' "${fb}" | head -1); do
	case "${pkg}" in
		grok-bot) req "grok-bot is in the Lite base image" 'apt-get install -y grok-bot' "${ROOT}/installer/cyberdeck-apply-image" ;;
		brave-browser) req "brave-browser is in the Lite base image" 'apt-get install -y --no-install-recommends brave-browser' "${ROOT}/build/amd64/config/hooks/normal/0500-cyberdeck-image.hook.chroot" ;;
		arduino|platformio)
			# the devtools hook runs for every profile and installs Arduino IDE 2 and PlatformIO
			if grep -q 'profile\|PROFILE\|lite' "${ROOT}/build/amd64/config/hooks/normal/0650-cyberdeck-devtools.hook.chroot"; then bad "devtools hook is profile-gated: ${pkg} would be missing on Lite"; else ok "${pkg}: the devtools hook installs it on every profile (Lite too)"; fi ;;
		*) inc "${pkg}" || inc "${pkg%-desktop}" && ok "first-boot extra ${pkg} is reachable on Lite" || {
			# catalog ids differ from package names for a few apps
			case "${pkg}" in
				gimp|krita|kdenlive|audacity|obs-studio|calibre|kicad|kdegames|virtualbox-7.2|code|signal-desktop) inc "${pkg}" && ok "first-boot extra ${pkg} is reachable on Lite" || bad "first-boot extra ${pkg} is not in the Install Extras catalog" ;;
				*) bad "first-boot extra ${pkg} is not in the Install Extras catalog" ;;
			esac; } ;;
	esac
done
for app in $(grep -o 'flathub org\.[A-Za-z0-9._]*\|flathub io\.[A-Za-z0-9._]*' "${fb}" "${ROOT}/build/amd64/config/hooks/normal/0500-cyberdeck-image.hook.chroot" | awk '{print $2}' | sort -u); do
	inc "${app}" && ok "Full Flatpak ${app} is offered on Lite" || bad "Full Flatpak ${app} is not in the catalog"
done
for app in $(sed -n 's/.*for app in \(.*\); do$/\1/p' "${fb}"); do
	inc "${app}" && ok "Full Flatpak ${app} is offered on Lite" || bad "Full Flatpak ${app} is not in the catalog"
done
# image-build installs that only Full does
for tag in docker-ce podman distrobox crun ollama meshtasticd; do
	inc "${tag}" && ok "Full image app ${tag} is offered on Lite" || bad "Full image app ${tag} is not in the catalog"
done
req "Full installs Docker + buildx + compose" 'docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin' "${ROOT}/installer/cyberdeck-apply-image"
req "Project Nomad is offered (it is only a setup icon on Full)" 'cyberdeck-nomad-setup --unattended' "${ROOT}/firstboot/cyberdeck-extras-install"

# --- the catalog itself
awk -F'\t' '/^#/ || NF < 4 { next } $1 == "Full-edition" { n++ ; if (($4 == "apt" || $4 == "existing") && $5 == "") e++ ; if ($4 !~ /^(apt|existing|flatpak)$/) m++ } END { exit !(n >= 20 && !e && !m) }' "${CAT}" \
	&& ok "the Full-edition group has $(awk -F'\t' '$1 == "Full-edition"' "${CAT}" | wc -l) installable entries (apt / flatpak / existing)" || bad "the Full-edition group is missing or has entries with no source"
awk -F'\t' '$2 == "everything-in-full" && $4 == "bundle" && $5 == "Full-edition" { f = 1 } END { exit !f }' "${CAT}" && ok "'Everything in Full' bundle row exists and targets Full-edition" || bad "no Everything in Full bundle row"
req "the catalog is shipped in every image" 'extras-catalog.txt' "${ROOT}/build/amd64/auto/config"
req "Meshtastic repo files ship in every image" 'usr/share/cyberdeck/meshtastic-archive-keyring.gpg' "${ROOT}/build/amd64/auto/config"
if [ "${fail}" = 0 ]; then echo "lite parity checks passed"; else echo "lite parity checks FAILED"; exit 1; fi
