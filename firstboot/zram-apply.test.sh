#!/bin/sh
# The helper accepts only off / 25 / 50 / 75 and writes the generator config.
set -eu
here=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
apply=$here/cyberdeck-zram-apply
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export CYBERDECK_ZRAM_TEST=1 CYBERDECK_ZRAM_SKIP_SYSTEMCTL=1
export CYBERDECK_ZRAM_CONF=$tmp/zram.conf

set +e
"$apply" on 10 >/dev/null 2>&1
code=$?
set -e
test "$code" -ne 0

"$apply" on 50
grep -q 'zram-size = ram / 2' "$tmp/zram.conf"
grep -q 'compression-algorithm = zstd' "$tmp/zram.conf"
grep -q 'swap-priority = 100' "$tmp/zram.conf"
grep -q '^\[zram0\]' "$tmp/zram.conf"

"$apply" on 25
grep -q 'zram-size = ram / 4$' "$tmp/zram.conf"
"$apply" on 75
grep -q 'zram-size = ram / 4 \* 3' "$tmp/zram.conf"
"$apply" off
if grep -q '^\[zram0\]' "$tmp/zram.conf"; then
	echo 'off mode still defines zram0' >&2
	exit 1
fi

grep -q 'zram-size = ram / 2' "$here/zram-generator.conf"
grep -q 'compression-algorithm = zstd' "$here/zram-generator.conf"
grep -q 'swap-priority = 100' "$here/zram-generator.conf"
grep -q '^systemd-zram-generator$' "$here/../packages/amd64/ci.list.chroot"
grep -q 'auth_admin' "$here/org.cyberdeck.zram.policy"
grep -q '<allow_any>no</allow_any>' "$here/org.cyberdeck.zram.policy"
if grep -q 'allow_any>yes' "$here/org.cyberdeck.zram.policy"; then
	echo 'policy must not be passwordless' >&2
	exit 1
fi
if grep -q nvidia "$apply" || grep -q amdgpu "$apply" || grep -q 'Intel' "$apply"; then
	echo 'zram apply must not depend on a GPU' >&2
	exit 1
fi
if grep -q sudo "$apply"; then
	echo 'the helper must not call sudo' >&2
	exit 1
fi
ensure=$here/cyberdeck-zram-ensure
CYBERDECK_ZRAM_TEST=1 CYBERDECK_ZRAM_CONF=$here/zram-generator.conf "$ensure" | grep -qx would-start
printf '%s\n' '# Compressed memory (zram) is off.' > "$tmp/off.conf"
CYBERDECK_ZRAM_TEST=1 CYBERDECK_ZRAM_CONF=$tmp/off.conf "$ensure" | grep -qx would-skip
grep -q 'cyberdeck-zram-ensure.service' "$here/../build/amd64/auto/config"
grep -q 'multi-user.target.wants/cyberdeck-zram-ensure.service' "$here/../build/amd64/auto/config"
echo PASS zram apply
