#!/bin/sh
# RC1.2: the installer has no Extras pages. Install Extras (the desktop app)
# is the only way to add extras, and it must not depend on any Calamares step.
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
fail=0
bad() {
	echo "installer pages: $*" >&2
	fail=1
}

sh "${root}/scripts/check-calamares-no-extras.sh" --source || fail=1

# Nothing outside the installer config may still call the removed step.
if [ -e "${root}/firstboot/cyberdeck-installer-extras" ]; then
	bad "firstboot/cyberdeck-installer-extras should be gone"
fi
if grep -rIl --exclude=profiles.test.sh -E 'cyberdeck-installer-extras|cyberdeckextras' "${root}/build" "${root}/installer" "${root}/.github/workflows" "${root}/packages/amd64" "${root}/firstboot" 2>/dev/null | grep -q .; then
	bad "something still refers to the removed extras step: $(grep -rIl --exclude=profiles.test.sh -E 'cyberdeck-installer-extras|cyberdeckextras' "${root}/build" "${root}/installer" "${root}/.github/workflows" "${root}/packages/amd64" "${root}/firstboot" | tr '\n' ' ')"
fi

# Install Extras stands on its own: catalog, loader, installer script, and GUI.
for f in branding/image/extras-catalog.txt firstboot/cyberdeck-catalog.sh firstboot/cyberdeck-extras-install firstboot/cyberdeck-extras-gui; do
	[ -f "${root}/${f}" ] || bad "Install Extras file is missing: ${f}"
done
# The catalog loads and has selectable rows.
# shellcheck source=/dev/null
. "${root}/firstboot/cyberdeck-catalog.sh"
CYBERDECK_EXTRAS_CATALOG="${root}/branding/image/extras-catalog.txt"
export CYBERDECK_EXTRAS_CATALOG
rows=$(mktemp)
cyberdeck_catalog_load > "${rows}"
if [ "$(awk -F '\037' 'NF' "${rows}" | wc -l)" -lt 5 ]; then
	bad "Install Extras catalog loaded fewer than 5 rows"
fi
rm -f "${rows}"
# A first-boot service may still read an old /etc/cyberdeck/installer-extras.conf
# but must skip it cleanly when the file does not exist (every RC1.2 install).
if ! grep -q '^if \[ -f "${conf}" \]; then' "${root}/firstboot/cyberdeck-extras"; then
	bad "first-boot extras no longer guards a missing installer-extras.conf"
fi

if [ "${fail}" -ne 0 ]; then
	exit 1
fi
echo "installer pages check passed"
