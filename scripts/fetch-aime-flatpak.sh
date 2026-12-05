#!/bin/sh
# Download the newest published AIME Flatpak (the aime-v* release marked
# Latest). The bundle is accepted only when its metadata matches that tag
# and its sha256 matches the SHA256SUMS published with the release.
set -eu

ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
DEST="${ROOT}/build/amd64/aime-flatpak"
REPO="${AIME_REPO:-venuspcs/cyberdeck-os}"

parse_recorded_sha() {
	awk '
		/\.flatpak/ && match($0, /[0-9a-f]{64}/) {
			print substr($0, RSTART, RLENGTH)
			found = 1
			exit
		}
		END { if (!found) exit 1 }
	'
}

metadata_has_version() {
	dir=$1
	ver=$2
	grep -Rqs "version=\"${ver}\"" "${dir}" && return 0
	grep -Rqs "version=${ver}" "${dir}" && return 0
	return 1
}

# Newest published aime-v* release. Prefer the one GitHub marks Latest.
# Drafts and pre-releases are not shipped in the ISO.
select_aime_tag() {
	python3 -c '
import json, sys
rels = json.load(sys.stdin)
published = [
    r for r in rels
    if str(r.get("tagName", "")).startswith("aime-v")
    and not r.get("isDraft")
    and not r.get("isPrerelease")
]
latest = [r for r in published if r.get("isLatest")]
pick = (latest or published or [None])[0]
if not pick:
    sys.exit(1)
print(pick["tagName"])
'
}

version_from_tag() {
	tag=$1
	case "${tag}" in
		aime-v[0-9]*) printf '%s\n' "${tag#aime-v}" ;;
		*)
			echo "Not an AIME release tag: ${tag}" >&2
			return 1
			;;
	esac
}

# flatpak build-import-bundle opens an existing ostree repo. A fresh
# mktemp directory has no objects/ and fails with:
#   error: opening repo: opendir(objects): No such file or directory
# archive-z2 is the mode that import accepts for this bundle. If that
# mode is rejected, bare-user is the next one to try.
import_bundle() {
	flatpak_file=$1
	repo=$2
	work=$3
	ostree init --repo="${repo}" --mode=archive-z2
	if flatpak build-import-bundle "${repo}" "${flatpak_file}"; then
		IMPORT_MODE=archive-z2
	else
		echo "flatpak build-import-bundle rejected ostree mode archive-z2; trying bare-user." >&2
		rm -rf "${repo}"
		mkdir -p "${repo}"
		ostree init --repo="${repo}" --mode=bare-user
		flatpak build-import-bundle "${repo}" "${flatpak_file}"
		IMPORT_MODE=bare-user
	fi
	ref=$(ostree --repo="${repo}" refs | head -n 1)
	if [ -z "${ref}" ]; then
		echo "The AIME bundle has no OSTree ref." >&2
		return 1
	fi
	# ostree checkout requires a destination that does not exist yet.
	# --user-mode keeps the GitHub runner from needing root to chown files.
	ostree --repo="${repo}" checkout --user-mode "${ref}" "${work}"
}

if [ "${1:-}" = "--self-test" ]; then
	got=$(printf '%s\n' 'flatpak	Record bundle checksum	0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef  AIME-aime-v1.0.8-x86_64.flatpak' | parse_recorded_sha)
	[ "${got}" = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef" ]
	tmp=$(mktemp -d)
	mkdir -p "${tmp}/files"
	printf '%s\n' '<release version="1.0.8"/>' > "${tmp}/files/app.metainfo.xml"
	metadata_has_version "${tmp}" "1.0.8"
	if metadata_has_version "${tmp}" "1.0.6"; then
		echo "version matcher accepted the wrong version" >&2
		exit 1
	fi
	[ "$(version_from_tag aime-v1.0.8)" = "1.0.8" ]
	tag=$(printf '%s\n' '[{"tagName":"v0.6.2-beta3.2","isDraft":false,"isPrerelease":true,"isLatest":false},{"tagName":"aime-v1.0.9","isDraft":true,"isPrerelease":false,"isLatest":false},{"tagName":"aime-v1.0.8","isDraft":false,"isPrerelease":false,"isLatest":true},{"tagName":"aime-v1.0.7","isDraft":false,"isPrerelease":false,"isLatest":false}]' | select_aime_tag)
	[ "${tag}" = "aime-v1.0.8" ]
	tag=$(printf '%s\n' '[{"tagName":"v0.9.0","isDraft":false,"isPrerelease":false,"isLatest":true},{"tagName":"aime-v1.0.8","isDraft":false,"isPrerelease":false,"isLatest":false}]' | select_aime_tag)
	[ "${tag}" = "aime-v1.0.8" ]
	if printf '%s\n' '[{"tagName":"aime-v9.9.9","isDraft":true,"isPrerelease":false,"isLatest":false}]' | select_aime_tag >/dev/null; then
		echo "a draft AIME release was selected" >&2
		exit 1
	fi
	printf 'bundle\n' > "${tmp}/AIME-aime-v1.0.8-x86_64.flatpak"
	(
		cd "${tmp}"
		sha256sum AIME-aime-v1.0.8-x86_64.flatpak > SHA256SUMS
		sha256sum -c SHA256SUMS
	)
	printf 'nope\n' > "${tmp}/AIME-aime-v1.0.8-x86_64.flatpak"
	if ( cd "${tmp}" && sha256sum -c SHA256SUMS >/dev/null 2>&1 ); then
		echo "a mismatched AIME sha256 was accepted" >&2
		exit 1
	fi
	rm -rf "${tmp}"
	if command -v ostree >/dev/null 2>&1; then
		uninit=$(mktemp -d)
		if ostree --repo="${uninit}" refs >/dev/null 2>"${uninit}/err"; then
			echo "an uninitialized directory opened as an ostree repo" >&2
			exit 1
		fi
		grep -q 'opendir(objects)' "${uninit}/err"
		repo=$(mktemp -d)
		ostree init --repo="${repo}" --mode=archive-z2
		test -d "${repo}/objects"
		ostree --repo="${repo}" refs >/dev/null
		if [ -n "${AIME_IMPORT_BUNDLE:-}" ]; then
			command -v flatpak >/dev/null 2>&1
			parent=$(mktemp -d)
			rm -rf "${repo}"
			repo=$(mktemp -d)
			import_bundle "${AIME_IMPORT_BUNDLE}" "${repo}" "${parent}/tree"
			if [ -n "${AIME_VERSION:-}" ]; then
				metadata_has_version "${parent}/tree" "${AIME_VERSION}"
			fi
			echo "imported bundle with ostree mode ${IMPORT_MODE}"
			rm -rf "${parent}"
		fi
		rm -rf "${uninit}" "${repo}"
		echo "ostree init archive-z2 ok"
	else
		echo "ostree is not installed; repo init check skipped"
	fi
	echo "aime checksum parser ok"
	exit 0
fi

command -v gh >/dev/null 2>&1 || { echo "gh is required to download the AIME Flatpak." >&2; exit 1; }

json=$(gh release list --repo "${REPO}" --limit 40 --json tagName,isDraft,isPrerelease,isLatest)
tag=$(printf '%s' "${json}" | select_aime_tag) || {
	echo "No published AIME release (aime-v*) was found." >&2
	exit 1
}
ver=$(version_from_tag "${tag}")
echo "AIME release ${tag} (${ver})"

stage=$(mktemp -d)
gh release download "${tag}" --repo "${REPO}" --dir "${stage}" --clobber \
	--pattern '*.flatpak' --pattern 'SHA256SUMS'
flatpak=$(find "${stage}" -type f -name '*.flatpak' -print -quit)
if [ -z "${flatpak}" ]; then
	echo "The AIME release ${tag} did not contain a .flatpak bundle." >&2
	exit 1
fi
if ! ( cd "${stage}" && sha256sum -c SHA256SUMS ); then
	echo "AIME flatpak sha256 does not match the published SHA256SUMS for ${tag}." >&2
	exit 1
fi
base=$(basename "${flatpak}")
actual=$(sha256sum "${flatpak}" | awk '{print $1}')

if ! command -v flatpak >/dev/null 2>&1 || ! command -v ostree >/dev/null 2>&1; then
	sudo apt-get update
	sudo DEBIAN_FRONTEND=noninteractive apt-get install -y flatpak ostree
fi
repo=$(mktemp -d)
parent=$(mktemp -d)
import_bundle "${flatpak}" "${repo}" "${parent}/tree"
echo "ostree repo mode ${IMPORT_MODE}"
if ! metadata_has_version "${parent}/tree" "${ver}"; then
	echo "AIME bundle metadata is not ${ver}." >&2
	rm -rf "${repo}" "${parent}" "${stage}"
	exit 1
fi
echo "AIME metadata version ${ver}"
rm -rf "${repo}" "${parent}"

rm -rf "${DEST}"
mkdir -p "${DEST}"
mv "${flatpak}" "${DEST}/${base}"
sha=$(gh release view "${tag}" --repo "${REPO}" --json targetCommitish --jq '.targetCommitish')
printf '%s  %s\n' "${actual}" "${base}" > "${DEST}/SHA256SUMS"
printf '%s\n' "${sha}" > "${DEST}/SOURCE-SHA"
printf '%s\n' "${ver}" > "${DEST}/VERSION"
printf '%s\n' "${tag}" > "${DEST}/RUN-ID"
ln -sfn "${base}" "${DEST}/AIME.flatpak"
rm -rf "${stage}"
echo "AIME flatpak sha256 ${actual}"
( cd "${DEST}" && sha256sum -c SHA256SUMS )
