#!/bin/sh
# Lite has no Docker; Nomad setup must install docker.io, docker-cli and docker-compose before compose up.
set -e
f="$(dirname "$0")/cyberdeck-nomad-setup"
grep -q 'install -y docker.io docker-cli docker-compose' "$f"
a=$(grep -n 'install -y docker.io docker-cli docker-compose' "$f" | head -1 | cut -d: -f1)
b=$(grep -n 'systemctl enable --now docker.service' "$f" | tail -1 | cut -d: -f1)
[ "$a" -lt "$b" ]
echo "PASS nomad docker install"
