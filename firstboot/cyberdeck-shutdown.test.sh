#!/bin/sh
# The 15s default stays. Docker and containerd are exempt so MySQL and
# Qdrant can finish. Nothing in the image may `compose stop` Nomad.
set -eu
here=$(CDPATH='' cd -- "$(dirname "$0")" && pwd)
root=$(CDPATH='' cd -- "${here}/.." && pwd)

fail() {
	echo "cyberdeck-shutdown: $*" >&2
	exit 1
}

stop="${root}/firstboot/cyberdeck-nomad-stop"
# Comments may name the command. Executable lines must not run it.
if grep -v '^[[:space:]]*#' "${stop}" | grep -E -q 'docker[[:space:]]+compose|docker-compose|compose[[:space:]]+stop'; then
	fail "nomad stop script still runs compose stop"
fi

unit="${root}/branding/image/systemd/cyberdeck-nomad-stop.service"
if [ -f "${unit}" ]; then
	fail "nomad stop unit is still shipped"
fi

apply="${root}/installer/cyberdeck-apply-image"
if grep -q 'systemctl enable "${unit}"' "${apply}" && grep -q 'cyberdeck-nomad-stop.service' "${apply}"; then
	# The enable loop must not name this unit. A disable line is required.
	if grep -E -q 'for unit in .*cyberdeck-nomad-stop\.service' "${apply}"; then
		fail "apply-image still enables the nomad stop unit"
	fi
fi
grep -q 'systemctl disable cyberdeck-nomad-stop.service' "${apply}" || fail "apply-image does not disable the nomad stop unit"
grep -q 'rm -f /etc/systemd/system/cyberdeck-nomad-stop.service' "${apply}" || fail "apply-image does not remove the nomad stop unit"

default="${root}/branding/image/systemd/10-cyberdeck-shutdown.conf"
grep -q 'DefaultTimeoutStopSec=15s' "${default}" || fail "15s default stop timeout is missing"

for svc in docker containerd; do
	drop="${root}/branding/image/systemd/${svc}.service.d/cyberdeck-stop-timeout.conf"
	grep -q 'TimeoutStopSec=90s' "${drop}" || fail "${svc} is not exempted from the 15s cap"
	grep -q "${svc}.service.d/cyberdeck-stop-timeout.conf" "${apply}" || fail "apply-image does not install the ${svc} stop timeout"
done

quit_drop="${root}/branding/image/systemd/plymouth-quit.service.d/cyberdeck-timeout.conf"
grep -q 'TimeoutStartSec=20' "${quit_drop}" || fail "plymouth-quit can still hold the login screen"
grep -q 'plymouth-quit.service.d/cyberdeck-timeout.conf' "${apply}" || fail "apply-image does not install the plymouth-quit timeout"
wait_unit="${root}/branding/image/systemd/plymouth-quit-wait.service"
grep -q 'ExecStart=/bin/true' "${wait_unit}" || fail "plymouth-quit-wait still runs plymouth --wait"
if grep -v '^[[:space:]]*#' "${wait_unit}" | grep -q 'plymouth --wait'; then
	fail "plymouth-quit-wait still runs plymouth --wait"
fi
grep -q '/usr/lib/systemd/system/plymouth-quit-wait.service' "${apply}" || fail "apply-image does not overwrite the vendor plymouth-quit-wait unit"
grep -q 'multi-user.target.wants/plymouth-quit-wait.service' "${apply}" || fail "apply-image does not drop the plymouth-quit-wait wants link"

echo "cyberdeck-shutdown test passed"
