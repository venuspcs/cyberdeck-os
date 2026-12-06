#!/bin/sh
# Lite and Full artifacts share a basename. The release workflow has to
# name them from the artifact path, and a rerun must not retitle the
# release as a private-test draft.
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
wf=$(cat "${root}/.github/workflows/release.yml")
printf '%s\n' "${wf}" | grep -q 'case "${iso}"'
if printf '%s\n' "${wf}" | grep -q 'case "${base}"'; then
	echo "release.yml still names the ISO from its basename" >&2
	exit 1
fi
if printf '%s\n' "${wf}" | grep -q 'private test'; then
	echo "release.yml still turns a rerun into a private test title" >&2
	exit 1
fi
name_of() {
	iso=$1
	case "${iso}" in
		*lite*) printf '%s\n' cyberdeck-os-amd64-lite.hybrid.iso ;;
		*) printf '%s\n' cyberdeck-os-amd64-full.hybrid.iso ;;
	esac
}
lite=iso-download/cyberdeck-os-amd64-lite/cyberdeck-os-amd64-amd64.hybrid.iso
full=iso-download/cyberdeck-os-amd64-full/cyberdeck-os-amd64-amd64.hybrid.iso
[ "$(basename "${lite}")" = "$(basename "${full}")" ]
[ "$(name_of "${lite}")" != "$(name_of "${full}")" ]
# The public pre-release attaches this checksum. *.sha256 is gitignored, so
# the file has to be tracked on purpose and match the script byte for byte.
sum="${root}/docs/releases/rc1.2-upgrade/rc1.2-inplace.sh.sha256"
if [ ! -f "${sum}" ]; then
	echo "missing docs/releases/rc1.2-upgrade/rc1.2-inplace.sh.sha256" >&2
	exit 1
fi
(
	cd "${root}/docs/releases/rc1.2-upgrade"
	sha256sum -c rc1.2-inplace.sh.sha256
)
got=$(awk 'NR==1 { print $1 }' "${sum}")
want=653e24fb330e3b26dec74d4f415fb032c1ebc10c5dbf756d8ba2ce3fe9434a5b
if [ "${got}" != "${want}" ]; then
	echo "rc1.2-inplace.sh sha256 is ${got}, want ${want}" >&2
	exit 1
fi
echo "release workflow check passed"
