#!/bin/sh
# Download the newest successful AIME Flatpak from the aime-beta1 workflow
# and check it against the checksum that workflow recorded.
# The display-scaling build is commit 14b96cc (kdeglobals dpi, talk keys,
# spoken "no model"). An older successful bundle is not accepted.
set -eu

ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
DEST="${ROOT}/build/amd64/aime-flatpak"
REPO="${AIME_REPO:-venuspcs/cyberdeck-os}"
MIN_SHA="${AIME_MIN_SHA:-14b96cc5c68335eccafefe5aa27c4cb892e42667}"
WORKFLOW="${AIME_WORKFLOW:-aime-flatpak.yml}"

parse_recorded_sha() {
	awk '
		/AIME-beta2-x86_64\.flatpak/ && match($0, /[0-9a-f]{64}/) {
			print substr($0, RSTART, RLENGTH)
			found = 1
			exit
		}
		END { if (!found) exit 1 }
	'
}

if [ "${1:-}" = "--self-test" ]; then
	got=$(printf '%s\n' 'flatpak	Record bundle checksum	0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef  AIME-beta2-x86_64.flatpak' | parse_recorded_sha)
	[ "${got}" = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef" ]
	echo "aime checksum parser ok"
	exit 0
fi

command -v gh >/dev/null 2>&1 || { echo "gh is required to download the AIME Flatpak." >&2; exit 1; }

export MIN_SHA REPO
json=$(gh run list --repo "${REPO}" --workflow "${WORKFLOW}" --branch aime-beta1 --status success --limit 15 --json databaseId,headSha,url)
run=$(printf '%s' "${json}" | python3 -c '
import json, os, subprocess, sys
min_sha = os.environ["MIN_SHA"]
repo = os.environ["REPO"]
runs = json.load(sys.stdin)
for run in runs:
    sha = run["headSha"]
    status = subprocess.check_output(
        ["gh", "api", f"repos/{repo}/compare/{min_sha}...{sha}", "--jq", ".status"],
        text=True,
    ).strip()
    if status in ("identical", "ahead"):
        print("%s %s %s" % (run["databaseId"], sha, run["url"]))
        sys.exit(0)
sys.exit(1)
' ) || {
	echo "No successful AIME Flatpak run on aime-beta1 includes ${MIN_SHA}." >&2
	exit 1
}

run_id=${run%% *}
rest=${run#* }
sha=${rest%% *}
url=${rest#* }

echo "AIME Flatpak run ${run_id} (${sha})"
echo "${url}"

recorded=$(gh run view "${run_id}" --repo "${REPO}" --log | parse_recorded_sha) || {
	echo "The AIME workflow log has no sha256 for AIME-beta2-x86_64.flatpak." >&2
	exit 1
}

rm -rf "${DEST}"
mkdir -p "${DEST}"
gh run download "${run_id}" --repo "${REPO}" --name AIME-beta2-x86_64 --dir "${DEST}"
flatpak=$(find "${DEST}" -type f -name 'AIME-beta2-x86_64.flatpak' -print -quit)
if [ -z "${flatpak}" ]; then
	echo "Artifact AIME-beta2-x86_64 did not contain the flatpak." >&2
	exit 1
fi
if [ "${flatpak}" != "${DEST}/AIME-beta2-x86_64.flatpak" ]; then
	mv "${flatpak}" "${DEST}/AIME-beta2-x86_64.flatpak"
fi
# Drop the zip wrapper directory gh sometimes leaves behind.
find "${DEST}" -mindepth 1 -type d -exec rm -rf {} + 2>/dev/null || true

actual=$(sha256sum "${DEST}/AIME-beta2-x86_64.flatpak" | awk '{print $1}')
if [ "${actual}" != "${recorded}" ]; then
	echo "AIME flatpak sha256 ${actual} does not match the workflow record ${recorded}." >&2
	exit 1
fi
printf '%s  %s\n' "${actual}" "AIME-beta2-x86_64.flatpak" > "${DEST}/SHA256SUMS"
printf '%s\n' "${sha}" > "${DEST}/SOURCE-SHA"
echo "AIME flatpak sha256 ${actual}"
( cd "${DEST}" && sha256sum -c SHA256SUMS )
