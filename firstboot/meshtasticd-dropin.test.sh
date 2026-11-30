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

# shellcheck source=nomad-meshtastic.sh
. "$here/nomad-meshtastic.sh"
CYBERDECK_MESHTASTICD=1
supply_skip_meshtastic meshtastic
CYBERDECK_MESHTASTICD=0
if supply_skip_meshtastic meshtastic; then
	echo 'a machine without meshtasticd skipped the supply app' >&2
	exit 1
fi
sql=$(nomad_meshtastic_sql 1)
printf '%s\n' "$sql" | grep -q "ui_location = 'https:9443'"
printf '%s\n' "$sql" | grep -q 'is_user_modified = 1'
printf '%s\n' "$sql" | grep -q 'https://localhost:9443'
if printf '%s\n' "$sql" | grep -q '8450'; then
	echo 'the update still mentions port 8450' >&2
	exit 1
fi
echo PASS meshtastic drop-in
