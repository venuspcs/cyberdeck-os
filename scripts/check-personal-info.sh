#!/bin/sh
# Repo-wide personal-info check. Also safe to run inside the built chroot
# when this script has been copied there: it walks from the repo root, or
# from / when CYBERDECK_CHECK_ROOT is set.
set -eu
here=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
if [ -n "${CYBERDECK_CHECK_ROOT:-}" ]; then
	export CYBERDECK_CHECK_ROOT
fi
exec node "${here}/check-personal-info.mjs"
