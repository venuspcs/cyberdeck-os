#!/bin/sh
# Lite has no Docker; Nomad setup must install docker.io, docker-cli and docker-compose before compose up.
set -e
f="$(dirname "$0")/cyberdeck-nomad-setup"
grep -q 'install -y docker.io docker-cli docker-compose' "$f"
a=$(grep -n 'install -y docker.io docker-cli docker-compose' "$f" | head -1 | cut -d: -f1)
b=$(grep -n 'systemctl enable --now docker.service' "$f" | tail -1 | cut -d: -f1)
[ "$a" -lt "$b" ]
grep -q 'install -y docker.io docker-cli docker-compose nginx' "$f"
grep -q 'command -v nginx' "$f"
grep -q 'disable --now nginx.service' "$f"
grep -q 'reset-failed cyberdeck-nomad-gate.service' "$f"
grep -q 'restart cyberdeck-nomad-gate-auth.service cyberdeck-nomad-gate.service' "$f"
root="$(dirname "$0")/.."
grep -q 'xdg-open http://127.0.0.1:8080\|127.0.0.1:8080' "$root/branding/image/desktop/Project-Nomad.desktop"
echo "PASS nomad docker install"
