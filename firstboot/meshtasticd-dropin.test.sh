#!/bin/sh
# The radio unit retries until the USB stick exists, and NOMAD's Open
# link uses the host meshtasticd page instead of port 8450.
set -eu
here=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
dropin=$(cat "$here/meshtasticd.service.d.conf")
rule=$(cat "$here/80-cyberdeck-meshtastic.rules")
printf '%s\n' "$dropin" | grep -q 'Restart=always'
printf '%s\n' "$dropin" | grep -q 'RestartSec=5'
printf '%s\n' "$dropin" | grep -q 'StartLimitIntervalSec=0'
printf '%s\n' "$dropin" | grep -q 'After=systemd-udev-settle.service'
printf '%s\n' "$rule" | grep -q '1a86'
printf '%s\n' "$rule" | grep -q '5512'
printf '%s\n' "$rule" | grep -q 'ENV{SYSTEMD_WANTS}="meshtasticd.service"'
if [ -f "$here/../lib/systemd/system/meshtasticd.service" ]; then
	echo 'the meshtasticd package unit must not be replaced' >&2
	exit 1
fi

echo PASS meshtastic drop-in
