#!/bin/sh
# The Flatpak build keeps a 7-character commit in /app/lib/aime/BUILD.
set -eu
here=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
yml=$(cat "$here/../flatpak/io.github.venuspcs.AIME.yml")
workflow=$(cat "$here/../../../.github/workflows/aime-flatpak.yml")
printf '%s\n' "$yml" | grep -q '/app/lib/aime/BUILD'
printf '%s\n' "$yml" | grep -q 'host/aime-priv'
printf '%s\n' "$workflow" | grep -q "git -c safe.directory='\\*' rev-parse --short=7 HEAD"
printf '%s\n' "$yml" | grep -q 'set -eu'
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
printf '%s\n' 'abcdef1234567890extra' > "$tmp/BUILD"
id=$(tr -cd '0-9a-fA-F' < "$tmp/BUILD" | head -c 7)
test "$id" = abcdef1
test "${#id}" -eq 7
echo PASS build stamp
