#!/bin/sh
# A network change refreshes Docker and the firewall, and the compose
# watcher still puts the cookie gate's trusted-header lines back.
set -eu
here=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

mkdir -p "$tmp/bin" "$tmp/empty"
cat > "$tmp/bin/docker" <<'EOF'
#!/bin/sh
if [ "$1" = info ]; then
	exit 0
fi
echo "unexpected docker $*" >&2
exit 1
EOF
cat > "$tmp/bin/systemctl" <<'EOF'
#!/bin/sh
printf '%s\n' "$*" >> "$CYBERDECK_SYSTEMCTL_LOG"
exit 0
EOF
cat > "$tmp/bin/sysctl" <<'EOF'
#!/bin/sh
exit 0
EOF
chmod 755 "$tmp/bin/"*

export PATH="$tmp/bin:$PATH"
export CYBERDECK_EGRESS_STAMP=$tmp/stamp
export CYBERDECK_EGRESS_LOCK=$tmp/lock
export CYBERDECK_DOCKER_DAEMON_JSON=$tmp/daemon.json
export CYBERDECK_LAN_FIREWALL=$tmp/bin/firewall
export CYBERDECK_SYSTEMCTL_LOG=$tmp/systemctl.log
export CYBERDECK_ROUTE_TEXT='default via 192.168.1.1 dev wlan0'
printf '%s\n' 'nameserver 192.168.1.1' > "$tmp/resolv"
export CYBERDECK_RESOLV=$tmp/resolv
: > "$tmp/systemctl.log"
cat > "$tmp/bin/firewall" <<'EOF'
#!/bin/sh
printf '%s\n' ran >> "$CYBERDECK_SYSTEMCTL_LOG"
exit 0
EOF
chmod 755 "$tmp/bin/firewall"

sh "$here/cyberdeck-docker-egress" refresh
grep -qx 'restart docker' "$tmp/systemctl.log"
grep -qx ran "$tmp/systemctl.log"
grep -q '"live-restore": true' "$tmp/daemon.json"
: > "$tmp/systemctl.log"
sh "$here/cyberdeck-docker-egress" refresh
if [ -s "$tmp/systemctl.log" ]; then
	echo 'the same route restarted Docker again' >&2
	exit 1
fi
printf '%s\n' 'nameserver 192.168.12.1' > "$tmp/resolv"
export CYBERDECK_ROUTE_TEXT='default via 192.168.12.1 dev wlan0'
sh "$here/cyberdeck-docker-egress" refresh
grep -qx 'restart docker' "$tmp/systemctl.log"

export CYBERDECK_NM_SETTLE=0
export CYBERDECK_DOCKER_EGRESS=$tmp/bin/egress
cat > "$tmp/bin/egress" <<'EOF'
#!/bin/sh
printf '%s\n' "$*" >> "$CYBERDECK_SYSTEMCTL_LOG"
exit 0
EOF
chmod 755 "$tmp/bin/egress"
: > "$tmp/systemctl.log"
sh "$here/95-cyberdeck-docker-egress" wlan0 down
if [ -s "$tmp/systemctl.log" ]; then
	echo 'a down event refreshed Docker' >&2
	exit 1
fi
sh "$here/95-cyberdeck-docker-egress" docker0 up
if [ -s "$tmp/systemctl.log" ]; then
	echo 'a docker bridge event refreshed Docker' >&2
	exit 1
fi
sh "$here/95-cyberdeck-docker-egress" wlan0 up
sh "$here/95-cyberdeck-docker-egress" wlan0 dhcp4-change
test "$(grep -c '^refresh$' "$tmp/systemctl.log")" -eq 2

grep -q 'WEBUI_AUTH_TRUSTED_EMAIL_HEADER=X-Cyberdeck-Email' "$here/nomad-gate-auth.py"
grep -q 'WEBUI_AUTH_TRUSTED_NAME_HEADER=X-Cyberdeck-Name' "$here/nomad-gate-auth.py"
grep -q 'ENABLE_SIGNUP=false' "$here/nomad-gate-auth.py"
grep -q 'DEFAULT_USER_ROLE=pending' "$here/nomad-gate-auth.py"
grep -q 'webui_mode on' "$here/cyberdeck-nomad-gate"
grep -q 'apply-bind' "$here/cyberdeck-nomad-bind.service"
echo PASS docker egress
