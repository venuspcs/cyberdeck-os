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
echo "release workflow check passed"
