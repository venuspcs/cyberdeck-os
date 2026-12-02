#!/bin/sh
# Download the newest successful AIME Flatpak built from branch aime-1.0.6.
# The bundle is accepted only when its metadata says 1.0.6 and the sha256
# matches the checksum that workflow printed.
set -eu

ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
DEST="${ROOT}/build/amd64/aime-flatpak"
REPO="${AIME_REPO:-venuspcs/cyberdeck-os}"
BRANCH="${AIME_BRANCH:-aime-1.0.6}"
WORKFLOW="${AIME_WORKFLOW:-aime-flatpak.yml}"
WANT_VERSION="${AIME_VERSION:-1.0.6}"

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
	got=$(printf '%s\n' 'flatpak	Record bundle checksum	0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef  AIME-1.0.6-x86_64.flatpak' | parse_recorded_sha)
	[ "${got}" = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef" ]
	tmp=$(mktemp -d)
	mkdir -p "${tmp}/files"
	printf '%s\n' '<release version="1.0.6"/>' > "${tmp}/files/app.metainfo.xml"
	metadata_has_version "${tmp}" "1.0.6"
	if metadata_has_version "${tmp}" "1.0.5"; then
		echo "version matcher accepted the wrong version" >&2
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
			metadata_has_version "${parent}/tree" "${WANT_VERSION}"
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

json=$(gh run list --repo "${REPO}" --workflow "${WORKFLOW}" --branch "${BRANCH}" --status success --limit 10 --json databaseId,headSha,url,conclusion)
run=$(printf '%s' "${json}" | python3 -c '
import json, sys
runs = json.load(sys.stdin)
if not runs:
    sys.exit(1)
run = runs[0]
print("%s %s %s" % (run["databaseId"], run["headSha"], run["url"]))
') || {
	echo "No successful AIME Flatpak run on ${BRANCH}." >&2
	exit 1
}

run_id=${run%% *}
rest=${run#* }
sha=${rest%% *}
url=${rest#* }
echo "AIME Flatpak run ${run_id} (${sha})"
echo "${url}"

recorded=$(gh run view "${run_id}" --repo "${REPO}" --log | parse_recorded_sha) || {
	echo "The AIME workflow log has no sha256 for a .flatpak bundle." >&2
	exit 1
}

rm -rf "${DEST}"
mkdir -p "${DEST}"
gh run download "${run_id}" --repo "${REPO}" --dir "${DEST}"
flatpak=$(find "${DEST}" -type f -name '*.flatpak' -print -quit)
if [ -z "${flatpak}" ]; then
	echo "The AIME run did not contain a .flatpak bundle." >&2
	exit 1
fi
base=$(basename "${flatpak}")
if [ "${flatpak}" != "${DEST}/${base}" ]; then
	mv "${flatpak}" "${DEST}/${base}"
	flatpak="${DEST}/${base}"
fi
find "${DEST}" -mindepth 1 -type d -exec rm -rf {} + 2>/dev/null || true

actual=$(sha256sum "${flatpak}" | awk '{print $1}')
if [ "${actual}" != "${recorded}" ]; then
	echo "AIME flatpak sha256 ${actual} does not match the workflow record ${recorded}." >&2
	exit 1
fi

if ! command -v flatpak >/dev/null 2>&1 || ! command -v ostree >/dev/null 2>&1; then
	sudo apt-get update
	sudo DEBIAN_FRONTEND=noninteractive apt-get install -y flatpak ostree
fi
repo=$(mktemp -d)
parent=$(mktemp -d)
import_bundle "${flatpak}" "${repo}" "${parent}/tree"
echo "ostree repo mode ${IMPORT_MODE}"
if ! metadata_has_version "${parent}/tree" "${WANT_VERSION}"; then
	echo "AIME bundle metadata is not ${WANT_VERSION}." >&2
	rm -rf "${repo}" "${parent}"
	exit 1
fi
echo "AIME metadata version ${WANT_VERSION}"
rm -rf "${repo}" "${parent}"

printf '%s  %s\n' "${actual}" "${base}" > "${DEST}/SHA256SUMS"
printf '%s\n' "${sha}" > "${DEST}/SOURCE-SHA"
printf '%s\n' "${WANT_VERSION}" > "${DEST}/VERSION"
printf '%s\n' "${run_id}" > "${DEST}/RUN-ID"
ln -sfn "${base}" "${DEST}/AIME.flatpak"
echo "AIME flatpak sha256 ${actual}"
( cd "${DEST}" && sha256sum -c SHA256SUMS )
