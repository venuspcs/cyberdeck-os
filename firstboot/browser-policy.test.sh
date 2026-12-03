#!/bin/sh
set -e
root="$(dirname "$0")/.."
j="$root/branding/image/browser-policies/cyberdeck-local-http.json"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d=={"HttpAllowlist":["127.0.0.1","localhost","[::1]"]}' "$j"
for d in etc/opt/chrome etc/brave etc/chromium; do grep -q "$d" "$root/build/amd64/auto/config"; done
echo "PASS browser policy"
