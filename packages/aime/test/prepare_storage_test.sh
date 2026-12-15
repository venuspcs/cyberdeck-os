#!/bin/sh
# aime-priv prepare-storage: the folder is made through one open handle on its parent.
set -eu
cd "$(dirname "$0")/.."
helper=host/aime-priv
fail=0
say() { printf '%s\n' "$1"; }
if [ "$(uname -s)" != Linux ]; then say "skip prepare-storage (Linux only)"; exit 0; fi
if [ "$(id -u)" -eq 0 ]; then say "skip prepare-storage (run as a normal user)"; exit 0; fi
base=$(mktemp -d "$HOME/.aime-storage-test.XXXXXX")
trap 'rm -rf "$base"' EXIT
run() { PKEXEC_UID="$(id -u)" AIME_PRIV_TEST=1 "$helper" prepare-storage "$1" 2>&1; }

out=$(run "$base/models") && [ -d "$base/models" ] && [ "$(stat -c '%a' "$base/models")" = 700 ] \
	&& say "ok   a new folder is created, mode 700" || { say "FAIL create: $out"; fail=1; }
out=$(run "$base/models") && say "ok   an empty folder is taken over" || { say "FAIL empty: $out"; fail=1; }
touch "$base/models/keep"
set +e
out=$(run "$base/models"); code=$?
set -e
[ "$code" -eq 3 ] && say "ok   a folder with files in it is refused" || { say "FAIL non-empty code=$code: $out"; fail=1; }

mkdir "$base/elsewhere"
ln -s "$base/elsewhere" "$base/link"
set +e
out=$(run "$base/link"); code=$?
set -e
[ "$code" -eq 3 ] && [ "$(stat -c '%a' "$base/elsewhere")" != 700 ] && say "ok   a link as the folder is refused" || { say "FAIL link code=$code: $out"; fail=1; }

echo file > "$base/file"
set +e
out=$(run "$base/file"); code=$?
set -e
[ "$code" -eq 3 ] && say "ok   a file as the folder is refused" || { say "FAIL file code=$code: $out"; fail=1; }

# The step that creates the folder refuses a parent that is not the folder that was checked.
fn=$(sed -n '/^make_owned_dir() {$/,/^}$/p' "$helper")
mkdir "$base/real" "$base/other"
ln -s "$base/other" "$base/swapped"
set +e
out=$(sh -c "$fn"'
make_owned_dir "$1" "$2" "$3"' sh "$base/swapped" new "$(id -u)" 2>&1); code=$?
set -e
[ "$code" -eq 3 ] && [ ! -e "$base/other/new" ] && say "ok   a parent swapped for a link is refused" || { say "FAIL swapped parent code=$code: $out"; fail=1; }
mkdir "$base/a"
set +e
out=$(sh -c "$fn"'
make_owned_dir "$1" "$2" "$3"' sh "$base/a/../real" new "$(id -u)" 2>&1); code=$?
set -e
[ "$code" -eq 3 ] && [ ! -e "$base/real/new" ] && say "ok   a parent that resolves somewhere else is refused" || { say "FAIL moved parent code=$code: $out"; fail=1; }

grep -q '^	PATH=/usr/sbin:/usr/bin:/sbin:/bin$' "$helper" && say "ok   the helper sets its own PATH as root" || { say "FAIL PATH"; fail=1; }
if command -v fakeroot >/dev/null 2>&1; then
	stub=$(mktemp -d)
	printf '#!/bin/sh\necho hijacked > "%s/hit"\n' "$stub" > "$stub/flatpak"; chmod 755 "$stub/flatpak"
	got=$(PATH="$stub:$PATH" fakeroot "$helper" hooks 2>&1 || true)
	[ "$got" = hooks-off ] && say "ok   the helper still runs as root with a hostile PATH" || { say "FAIL fakeroot hooks: $got"; fail=1; }
	rm -rf "$stub"
fi
[ "$fail" -eq 0 ] && say "PASS prepare-storage" || exit 1
