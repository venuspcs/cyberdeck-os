#!/bin/sh
# Host-helper proofs: symlink refusal, apt Ollama plan, root test hooks, remembered spawn.
set -eu
cd "$(dirname "$0")/.."
helper=host/aime-priv
fail=0
say() { printf '%s\n' "$1"; }

# H2: a symlink whose parent resolves to /etc is refused and /etc is untouched.
base=$(mktemp -d)
mkdir -p "$base/u"
ln -s /etc "$base/u/etclink"
name=aime-h2-proof-$$
set +e
out=$(PKEXEC_UID="$(id -u)" AIME_PRIV_TEST=1 "$helper" prepare-storage "$base/u/etclink/$name" 2>&1)
code=$?
set -e
if [ "$code" -eq 3 ] && [ ! -d "/etc/$name" ]; then
	say "ok   H2 symlink to /etc is refused"
else
	say "FAIL H2 code=$code dir=$( [ -d "/etc/$name" ] && echo created || echo absent )"
	printf '%s\n' "$out"
	fail=1
fi
rm -rf "$base"

# chmod must not follow a symlink swapped in after the directory was created.
link=$(mktemp -d)
target=$(mktemp)
chmod 644 "$target"
ln -sf "$target" "$link/swapped"
set +e
python3 -c 'import os,sys; os.chmod(sys.argv[1], 0o700, follow_symlinks=False)' "$link/swapped" >/tmp/aime-chmod.out 2>&1
ccode=$?
set -e
mode=$(stat -c '%a' "$target")
if [ "$ccode" -ne 0 ] && [ "$mode" = 644 ]; then
	say "ok   chmod does not follow a swapped symlink"
else
	say "FAIL chmod follow code=$ccode mode=$mode"
	fail=1
fi
rm -rf "$link" "$target"

# N2: apt-based distros get the pinned tarball instead of a refusal.
set +e
plan=$(AIME_PRIV_TEST=1 AIME_PM=apt "$helper" install-ollama 2>&1)
code=$?
set -e
case "$plan" in
	*"would-ollama apt https://github.com/ollama/ollama/releases/download/v0.9.6/ollama-linux-amd64.tgz e6cf44273391ad14835e556627a77f0e80bd18f3cdddca38ef5be215710e1871"*)
		[ "$code" -eq 0 ] && say "ok   N2 apt plan is the pinned tarball" || { say "FAIL N2 exit $code"; fail=1; }
		;;
	*) say "FAIL N2 plan: $plan"; fail=1 ;;
esac

# L10: as root the test hooks are ignored. fakeroot makes id -u report 0.
if command -v fakeroot >/dev/null 2>&1; then
	got=$(fakeroot env AIME_PRIV_TEST=1 "$helper" hooks 2>&1 || true)
	case "$got" in
		*hooks-off*) say "ok   L10 root ignores test hooks" ;;
		*) say "FAIL L10: $got"; fail=1 ;;
	esac
else
	say "FAIL L10 fakeroot is missing"
	fail=1
fi
got=$(AIME_PRIV_TEST=1 "$helper" hooks 2>&1 || true)
case "$got" in
	*hooks-on*) say "ok   L10 non-root tests still opt in" ;;
	*) say "FAIL L10 non-root: $got"; fail=1 ;;
esac

# N1/M1: the guard blocks sudo by name. The GUI command is the absolute binary, and that binary runs.
guard=flatpak/flatpak-spawn-guard.sh
set +e
"$guard" --host /usr/bin/sudo -S -p '' -k -- /usr/libexec/aime/aime-priv setup-zram >/tmp/aime-guard.out 2>&1
gcode=$?
set -e
if [ "$gcode" -eq 126 ]; then say "ok   N1 guard refuses sudo"; else say "FAIL N1 guard exit $gcode"; fail=1; fi

stub=$(mktemp -d)
cat > "$stub/flatpak-spawn" <<'EOF'
#!/usr/bin/dash
printf '%s\n' "$*" > "$AIME_SPAWN_LOG"
exit 0
EOF
chmod 755 "$stub/flatpak-spawn"
cp -a /usr/bin/dash "$stub/dash"
logdir=$(mktemp -d)
log=$logdir/log
if bwrap --ro-bind / / --bind "$stub" /usr/bin --bind "$logdir" "$logdir" --setenv AIME_SPAWN_LOG "$log" -- \
	/usr/bin/flatpak-spawn --host /usr/bin/sudo -S -p '' -k -- /usr/libexec/aime/aime-priv setup-zram \
	&& grep -q 'aime-priv setup-zram' "$log"
then
	say "ok   M1 absolute flatpak-spawn runs the helper argv"
else
	say "FAIL M1 bwrap"
	fail=1
fi
rm -rf "$stub" "$logdir"

[ "$fail" -eq 0 ] && say "PASS host findings" || exit 1
