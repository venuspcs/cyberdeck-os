#!/bin/sh
# Install All Updates uses NOMAD's single-app update API, one app at a time.
set -eu
here=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"; [ -n "${srv:-}" ] && kill "$srv" 2>/dev/null || true' EXIT

python3 - "$tmp/hits" <<'PY' &
import json, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
hits = sys.argv[1]
services = [
    {"service_name": "nomad_it_tools", "friendly_name": "IT Tools", "installed": True,
     "available_update_version": "2024.10", "is_link_tile": False, "is_custom": False},
    {"service_name": "nomad_cyberchef", "friendly_name": "CyberChef", "installed": True,
     "available_update_version": None, "is_link_tile": False, "is_custom": False},
    {"service_name": "link", "friendly_name": "A link", "installed": True,
     "available_update_version": "9", "is_link_tile": True, "is_custom": False},
    {"service_name": "nomad_admin", "friendly_name": "Admin", "installed": True,
     "available_update_version": "2", "is_link_tile": False, "is_custom": False},
    {"service_name": "mine", "friendly_name": "Mine", "installed": True,
     "available_update_version": "latest", "is_link_tile": False, "is_custom": True},
]
class H(BaseHTTPRequestHandler):
    def log_message(self, *args):
        return
    def _body(self):
        n = int(self.headers.get('Content-Length') or 0)
        return json.loads(self.rfile.read(n).decode() or '{}')
    def _send(self, code, payload):
        raw = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)
    def do_GET(self):
        if self.path != '/api/system/services':
            self._send(404, {})
            return
        self._send(200, services)
    def do_POST(self):
        body = self._body()
        open(hits, 'a').write(self.path + ' ' + json.dumps(body) + '\n')
        if body.get('service_name') == 'mine':
            self._send(400, {'success': False, 'message': 'pull failed'})
            return
        self._send(200, {'success': True, 'message': 'updated'})
ThreadingHTTPServer(('127.0.0.1', 18083), H).serve_forever()
PY
srv=$!
i=0
while ! curl -fsS -o /dev/null http://127.0.0.1:18083/api/system/services; do
	i=$((i + 1))
	[ "$i" -gt 50 ] && exit 1
	sleep 0.05
done
set +e
out=$(CYBERDECK_NOMAD_URL=http://127.0.0.1:18083 sh "$here/cyberdeck-nomad-update-all")
rc=$?
set -e
printf '%s\n' "$out"
test "$rc" -eq 1
printf '%s\n' "$out" | grep -q '1/3 IT Tools'
printf '%s\n' "$out" | grep -q '3/3 Admin'
printf '%s\n' "$out" | grep -q 'failed: pull failed'
hits=$(cat "$tmp/hits")
printf '%s\n' "$hits" | head -1 | grep -q '/api/system/services/update'
printf '%s\n' "$hits" | head -1 | grep -q 'nomad_it_tools'
printf '%s\n' "$hits" | grep -q '/api/system/services/custom/update'
printf '%s\n' "$hits" | tail -1 | grep -q 'nomad_admin'
if printf '%s\n' "$hits" | grep -q nomad_cyberchef; then
	echo 'an up to date app was updated' >&2
	exit 1
fi

printf '%s\n' '<html><body><p>hi</p></body></html>' > "$tmp/layout.edge"
set +e
sh "$here/cyberdeck-nomad-update-ui" patch "$tmp/layout.edge" "$here/cyberdeck-update-all.js"
code=$?
set -e
test "$code" -eq 10
grep -q 'cyberdeck-update-all' "$tmp/layout.edge"
grep -q 'Install All Updates' "$tmp/layout.edge"
grep -q '/api/system/services/update' "$tmp/layout.edge"
before=$(cat "$tmp/layout.edge")
sh "$here/cyberdeck-nomad-update-ui" patch "$tmp/layout.edge" "$here/cyberdeck-update-all.js"
test "$(cat "$tmp/layout.edge")" = "$before"
echo PASS nomad update all
