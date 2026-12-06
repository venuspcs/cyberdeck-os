#!/bin/bash
# CI test for the fixes found by running the RC1.1 -> RC1.2 upgrade on real hardware:
#   1. the Secure Boot key (MOK) prompt can never block an unattended run
#   2. Install Extras is single-instance
#   3. the testing-warning answer in installer-extras.conf is honored (Lite and Full)
#   4. Chrome timer on Lite   5. Grok Bot in Lite   6. conky-all   7. Flatpaks system-wide only
#   8. Lite can reach everything Full ships (see scripts/check-lite-parity.sh)
# Behavior is tested with fake mokutil / flatpak / flock in PATH. No root, no network.
set -u
ROOT=$(CDPATH='' cd -- "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d); trap 'rm -rf "${tmp}"' EXIT
fail=0
ok() { echo "ok   $*"; }
bad() { echo "FAIL $*"; fail=1; }
has() { grep -q -- "$2" "$1" && ok "$3" || bad "$3 (missing: $2 in ${1#"${ROOT}"/})"; }
hasnt() { if grep -q -- "$2" "$1"; then bad "$3 (found: $2 in ${1#"${ROOT}"/})"; else ok "$3"; fi; }

SB=${ROOT}/firstboot/cyberdeck-secureboot-sign
X=${ROOT}/firstboot/cyberdeck-extras-install
U=${ROOT}/scripts/rc1.2-inplace.sh.in
mkdir -p "${tmp}/bin" "${tmp}/state" "${tmp}/mok"

check_mok() {
	echo "== 1. MOK enrollment never blocks"
	# a fake mokutil: state comes from files, every call is logged
	cat > "${tmp}/bin/mokutil" <<'FAKE'
#!/bin/sh
echo "mokutil $*" >> "${FAKE_LOG}"
case "$1" in
	--sb-state) cat "${FAKE_SB}" ;;
	--test-key) cat "${FAKE_TESTKEY}" ;;
	--list-new) cat "${FAKE_LISTNEW}" ;;
	--import) echo "PASSWORD PROMPT" >&2; exit 0 ;;
esac
FAKE
	chmod +x "${tmp}/bin/mokutil"
	export FAKE_LOG=${tmp}/mok.log FAKE_SB=${tmp}/sb FAKE_TESTKEY=${tmp}/tk FAKE_LISTNEW=${tmp}/ln
	export CYBERDECK_MOK_DIR=${tmp}/mok CYBERDECK_MOK_STATE=${tmp}/state
	: > "${tmp}/mok/MOK.der"
	keydir=${tmp}/mok state=${tmp}/state needed=${tmp}/state/mok-enroll-needed cert_cn="Cyberdeck OS module signing"
	eval "$(sed -n '/^mok_status() {/,/^}/p;/^mok_instructions() {/,/^}/p;/^mok_enroll_visible() {/,/^}/p;/^mok_finish() {/,/^}/p' "${SB}")"
	run_status() { PATH=${tmp}/bin:${PATH} mok_status; }
	echo "SecureBoot disabled" > "${tmp}/sb"; echo "MOK.der is not enrolled" > "${tmp}/tk"; : > "${tmp}/ln"
	[ "$(run_status)" = not-needed ] && ok "Secure Boot off -> not-needed" || bad "Secure Boot off must be not-needed"
	echo "SecureBoot enabled" > "${tmp}/sb"
	[ "$(run_status)" = needed ] && ok "enabled, not enrolled, nothing queued -> needed" || bad "expected needed"
	echo "${tmp}/mok/MOK.der is already enrolled" > "${tmp}/tk"
	[ "$(run_status)" = enrolled ] && ok "already enrolled -> enrolled" || bad "expected enrolled"
	echo "MOK.der is not enrolled" > "${tmp}/tk"; printf '[key 1]\nSubject: CN=Cyberdeck OS module signing\n' > "${tmp}/ln"
	[ "$(run_status)" = pending ] && ok "already queued -> pending" || bad "expected pending"
	: > "${tmp}/ln"
	# the decision: deferred (no terminal / --no-enroll) must never call mokutil --import
	: > "${FAKE_LOG}"; rm -f "${needed}"
	out=$(mode=defer PATH=${tmp}/bin:${PATH} mok_finish </dev/null 2>&1)
	if grep -q -- '--import' "${FAKE_LOG}"; then bad "--no-enroll called mokutil --import"; else ok "--no-enroll never calls mokutil --import"; fi
	[ -e "${needed}" ] && ok "--no-enroll leaves the 'enrollment needed' marker" || bad "marker mok-enroll-needed missing"
	printf '%s\n' "${out}" | grep -q 'sudo cyberdeck-secureboot-sign --enroll' && ok "deferred message tells the user the one command" || bad "no plain instructions in the deferred message"
	: > "${FAKE_LOG}"
	out=$(mode=auto PATH=${tmp}/bin:${PATH} mok_finish </dev/null 2>&1)
	if grep -q -- '--import' "${FAKE_LOG}"; then bad "no-terminal run called mokutil --import"; else ok "no terminal (stdin/stdout not a tty) -> no prompt"; fi
	: > "${FAKE_LOG}"
	out=$(mode=enroll PATH=${tmp}/bin:${PATH} mok_finish </dev/null 2>&1)
	if grep -q -- '--import' "${FAKE_LOG}"; then bad "--enroll without a terminal called mokutil --import"; else ok "--enroll without a terminal -> no hidden prompt"; fi
	# already-enrolled and pending are never re-imported
	echo "is already enrolled" > "${tmp}/tk"; : > "${FAKE_LOG}"
	mode=enroll PATH=${tmp}/bin:${PATH} mok_finish >/dev/null 2>&1 </dev/null
	grep -q -- '--import' "${FAKE_LOG}" && bad "enrolled key re-imported" || ok "enrolled key is not imported again"
	# structure: the only mokutil --import is inside the visible enroll function, plain-English steps present
	[ "$(grep -c 'mokutil --import "' "${SB}")" = 1 ] && ok "exactly one mokutil --import" || bad "more than one mokutil --import"
	sed -n '/^mok_enroll_visible() {/,/^}/p' "${SB}" | grep -q 'mokutil --import' && ok "it is inside mok_enroll_visible" || bad "mokutil --import is outside mok_enroll_visible"
	has "${SB}" 'Enroll MOK  ->  Continue  ->  Yes' "instructions name the blue-screen steps"
	has "${SB}" 'one-time password' "instructions ask for a one-time password"
	has "${X}" 'cyberdeck-secureboot-sign --no-enroll </dev/null' "Install Extras signs with --no-enroll and no stdin"
	has "${X}" 'mok_notice' "Install Extras prints the enrollment notice at the end"
	has "${ROOT}/firstboot/cyberdeck-secureboot-sign.desktop" 'cyberdeck-secureboot-sign --enroll' "menu launcher uses --enroll (it has a terminal)"
	has "${ROOT}/build/amd64/auto/config" 'cyberdeck-secureboot-sign.desktop' "the launcher is shipped in the image"
	# upgrade: one visible step, last, on /dev/tty, skippable, never in the extras pipe
	has "${U}" 'Secure Boot key (only if this computer needs it)' "upgrade has the Secure Boot step"
	has "${U}" '--enroll </dev/tty >/dev/tty' "upgrade asks on /dev/tty, not through tee"
	has "${U}" '--no-mok' "upgrade has --no-mok"
	has "${U}" 'cyberdeck-extras-install ${ids} ${ackflag} </dev/null' "upgrade runs extras with stdin closed"
	a=$(grep -n 'Finish the Install Extras' "${U}" | head -1 | cut -d: -f1); b=$(grep -n 'Secure Boot key (only' "${U}" | head -1 | cut -d: -f1); c=$(grep -n '^step "Done"' "${U}" | head -1 | cut -d: -f1)
	[ "${a}" -lt "${b}" ] && [ "${b}" -lt "${c}" ] && ok "Secure Boot step comes after the extras and just before Done" || bad "Secure Boot step is not last"
	sh -n "${SB}" && ok "sh -n cyberdeck-secureboot-sign" || bad "syntax"
}

check_lock() {
	echo "== 2. Install Extras is single-instance"
	command -v flock >/dev/null 2>&1 || { echo "skip flock not installed"; return 0; }
	export CYBERDECK_EXTRAS_LOCK=${tmp}/extras.lock
	unset CYBERDECK_EXTRAS_LOCK_HELD
	eval "$(sed -n '/^acquire_extras_lock() {/,/^}/p' "${X}")"
	# run A takes the lock and holds it; run B (another process) must not get it
	( acquire_extras_lock && echo A-has-lock > "${tmp}/a" && sleep 6 ) &
	apid=$!
	for _ in 1 2 3 4 5 6 7 8 9 10; do [ -e "${tmp}/a" ] && break; sleep 0.3; done
	( CYBERDECK_EXTRAS_LOCK_WAIT=1 acquire_extras_lock >/dev/null 2>&1 ) && bad "a second instance got the lock while the first held it" || ok "second instance waits, then gives up (exit 1, nothing changed)"
	# a nested call inside the holder (inherited marker) must not wait on itself
	( acquire_extras_lock >/dev/null 2>&1 && ( CYBERDECK_EXTRAS_LOCK_WAIT=1 acquire_extras_lock >/dev/null 2>&1 ) ) \
		&& ok "a nested call inside the same run does not deadlock" || bad "nested call blocked on its own lock"
	kill "${apid}" 2>/dev/null; wait "${apid}" 2>/dev/null
	( CYBERDECK_EXTRAS_LOCK_WAIT=1 acquire_extras_lock >/dev/null 2>&1 ) && ok "lock is free again after the first run ends" || bad "lock stuck after the holder exited"
	has "${X}" 'acquire_extras_lock || exit 75' "the lock is taken before any install work, for every run"
	hasnt "${X}" 'continuing" | tee' "no 'continue anyway' after a lock timeout"
	# the 'second process' seen under ps was the \$( ( ... ) ) subshell, not a re-exec: assert there is no exec of itself
	if grep -nE 'exec .*(cyberdeck-extras-install|\$0)|pkexec .*cyberdeck-extras-install' "${X}" | grep -v '^[0-9]*:\s*#' | grep -q .; then bad "the installer re-executes itself"; else ok "the installer never re-executes itself"; fi
}

# Run cyberdeck-extras-install as "root" (fake id) in dry-run mode with a fake config.
run_extras() { # conf-content, args...
	printf '%s' "$1" > "${tmp}/conf"; shift
	printf '#!/bin/sh\nif [ "$1" = -u ]; then echo 0; else /usr/bin/id "$@"; fi\n' > "${tmp}/bin/id"; chmod +x "${tmp}/bin/id"
	: > "${tmp}/extras.log"
	PATH=${tmp}/bin:${PATH} CYBERDECK_EXTRAS_DRY_RUN=1 CYBERDECK_EXTRAS_LOG=${tmp}/extras.log \
		CYBERDECK_INSTALLER_EXTRAS_CONF=${tmp}/conf CYBERDECK_STATE_DIR=${tmp}/state \
		CYBERDECK_EXTRAS_CATALOG=${ROOT}/branding/image/extras-catalog.txt "${X}" "$@" >/dev/null 2>&1
}

check_ack() {
	echo "== 3. ack=yes / artex=yes in installer-extras.conf is honored on both editions"
	run_extras $'ack=yes\nartex=yes\n' artex && ok "ack=yes: artex installs without --i-acknowledge on the command line" || bad "artex FAILED although ack=yes"
	run_extras $'ack=no\nartex=yes\n' artex && bad "artex installed without any acknowledgement" || ok "no ack anywhere: artex is still refused"
	rm -f "${tmp}/state/artex-ack"; : > "${tmp}/state/artex-ack"
	run_extras $'ack=no\n' artex && ok "an earlier acknowledgement (artex-ack) is honored" || bad "artex-ack marker ignored"
	rm -f "${tmp}/state/artex-ack"
	run_extras $'artex=yes\n' gimp && ok "other extras are unaffected" || bad "gimp failed"
	# the upgrade: same rule for both editions, artex added when artex=yes, never the old artex-ack-only test
	has "${U}" 'confval ack' "upgrade reads ack from installer-extras.conf"
	has "${U}" 'confval artex' "upgrade reads artex from installer-extras.conf"
	has "${U}" '\[ "${ACK}" = 1 \] && ackflag="--i-acknowledge"' "upgrade passes --i-acknowledge when ack is recorded (Lite and Full)"
	hasnt "${U}" '\[ -e "${STATE}/artex-ack" \] && ackflag' "the artex-ack-only flag test is gone"
	# run the upgrade's id logic against fake files
	STATE=${tmp}/state; CONF=${tmp}/conf
	eval "$(sed -n '/^confval() {/p' "${U}")"
	printf 'ack=yes\nartex=yes\n' > "${CONF}"
	[ "$(confval ack)" = yes ] && [ "$(confval artex)" = yes ] && ok "confval parses the Lite-style conf" || bad "confval"
}

check_base_apps() {
	echo "== 4-6. Lite base: Chrome timer, Grok Bot, conky-all"
	AI=${ROOT}/installer/cyberdeck-apply-image
	lite=$(sed -n '/^	if \[ "${profile}" = lite \]; then/,/^	else$/p' "${AI}")
	printf '%s\n' "${lite}" | grep -q 'systemctl enable cyberdeck-chrome.timer' && ok "Lite branch enables cyberdeck-chrome.timer" || bad "Lite branch does not enable the Chrome timer"
	printf '%s\n' "${lite}" | grep -q 'apt-get install -y grok-bot' && ok "Lite branch installs grok-bot while the image is built" || bad "Lite does not install grok-bot"
	printf '%s\n' "${lite}" | grep -q 'did not install in the Lite image' && ok "a missing grok-bot fails the Lite build (no silent gap)" || bad "no build failure for a missing grok-bot"
	# the units and the installer are in every image (the Lite hook enables an existing unit)
	has "${AI}" 'cyberdeck-chrome.timer" /etc/systemd/system' "the Chrome timer unit is installed in every image"
	has "${ROOT}/build/amd64/auto/config" 'usr/sbin/cyberdeck-chrome-install' "cyberdeck-chrome-install is in every image"
	has "${ROOT}/firstboot/cyberdeck-apt-source.sh" '^cyberdeck_grok_bot_apt_source()' "Grok Bot apt source is its own function"
	# grok-bot cannot be in lite.list.chroot: its repo is not in the chroot when live-build installs lists
	hasnt "${ROOT}/packages/amd64/lite.list.chroot" '^grok-bot$' "grok-bot is installed by the Lite image hook, not the package list (repo not configured yet)"
	# VS Code and Signal are not in Lite's base image
	for pkg in code signal-desktop; do
		grep -qx "${pkg}" "${ROOT}/packages/amd64/lite.list.chroot" && bad "${pkg} must not be in the Lite base" || ok "${pkg} is not in the Lite base"
	done
	# upgrade
	has "${U}" 'systemctl enable --now cyberdeck-chrome.timer' "upgrade enables and starts the Chrome timer"
	has "${U}" 'cyberdeck-chrome-install' "upgrade installs Chrome now if it is missing"
	has "${U}" 'apt-get install -y grok-bot' "upgrade installs grok-bot if missing"
	has "${U}" 'cyberdeck_grok_bot_apt_source' "upgrade uses the Grok Bot apt source function"
	has "${U}" 'apt-get install -y conky-all' "upgrade installs conky-all if /usr/bin/conky is missing"
	has "${U}" '\[ -x /usr/bin/conky \]' "upgrade checks /usr/bin/conky first"
	for f in usr/lib/cyberdeck/apt-source.sh usr/sbin/cyberdeck-chrome-install etc/systemd/system/cyberdeck-chrome.timer etc/systemd/system/cyberdeck-chrome.service usr/sbin/cyberdeck-secureboot-sign; do
		grep -q "${f}" "${ROOT}/scripts/build-upgrade.sh" && ok "upgrade payload carries ${f}" || bad "payload lacks ${f}"
	done
	for l in lite ci alpha3; do
		grep -qx conky-all "${ROOT}/packages/amd64/${l}.list.chroot" && ok "conky-all in ${l}.list.chroot" || bad "conky-all missing from ${l}.list.chroot"
	done
}

check_mok
check_lock
check_ack
check_base_apps
echo
if [ "${fail}" = 0 ]; then echo "rc1.2 fix checks passed"; else echo "rc1.2 fix checks FAILED"; exit 1; fi
