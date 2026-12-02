#!/bin/sh
# Page, /api, and websocket through nginx. The password is accepted once.
# Later calls send Open WebUI's Bearer token and the session cookie.
# This does not run on the Rig or the Cyberdeck.
set -eu
if ! command -v nginx >/dev/null 2>&1; then
	echo SKIP nomad gate flow
	exit 0
fi
here=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
tmp=$(mktemp -d)
helper_pid=
up_pid=
nginx_pid=
cleanup() {
	if [ -n "$nginx_pid" ]; then kill "$nginx_pid" 2>/dev/null || true; fi
	if [ -n "$helper_pid" ]; then kill "$helper_pid" 2>/dev/null || true; fi
	if [ -n "$up_pid" ]; then kill "$up_pid" 2>/dev/null || true; fi
	rm -rf "$tmp"
}
trap cleanup EXIT

openssl req -x509 -newkey rsa:2048 -sha256 -days 1 -nodes \
	-keyout "$tmp/key.pem" -out "$tmp/cert.pem" -subj '/CN=cyberdeck-nomad' >/dev/null 2>&1
printf '%s' '0123456789abcdef0123456789abcdef' > "$tmp/session.key"
cat > "$tmp/upstream.py" <<'PY'
import json, os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import base64, hashlib
LOG = os.environ['GATE_FLOW_LOG']
class H(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, fmt, *args):
        return
    def _note(self):
        rec = {
            'path': self.path.split('?', 1)[0],
            'auth': self.headers.get('Authorization') or '',
            'email': self.headers.get('X-Cyberdeck-Email') or '',
            'name': self.headers.get('X-Cyberdeck-Name') or '',
            'upgrade': (self.headers.get('Upgrade') or '').lower(),
        }
        with open(LOG, 'a') as fh:
            fh.write(json.dumps(rec) + '\n')
        return rec
    def do_GET(self):
        rec = self._note()
        if rec['upgrade'] == 'websocket':
            key = self.headers.get('Sec-WebSocket-Key', '')
            accept = base64.b64encode(hashlib.sha1((key + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest()).decode()
            self.send_response(101)
            self.send_header('Upgrade', 'websocket')
            self.send_header('Connection', 'Upgrade')
            self.send_header('Sec-WebSocket-Accept', accept)
            self.send_header('Content-Length', '0')
            self.send_header('Connection', 'close')
            self.end_headers()
            self.close_connection = True
            return
        body = b'{"ok":true}'
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Connection', 'close')
        self.end_headers()
        self.wfile.write(body)
        self.close_connection = True
ThreadingHTTPServer(('127.0.0.1', 18080), H).serve_forever()
PY
GATE_FLOW_LOG=$tmp/upstream.log python3 "$tmp/upstream.py" >"$tmp/up.err" 2>&1 &
up_pid=$!
CYBERDECK_GATE_FAKE=alice:secret \
	CYBERDECK_GATE_KEY=$tmp/session.key \
	CYBERDECK_GATE_SOCK=$tmp/auth.sock \
	CYBERDECK_GATE_LOG=$tmp/gate.log \
	python3 "$here/nomad-gate-auth.py" &
helper_pid=$!
i=0
while [ ! -S "$tmp/auth.sock" ]; do
	i=$((i + 1))
	if [ "$i" -gt 50 ]; then
		echo 'auth helper did not start' >&2
		exit 1
	fi
	sleep 0.05
done
cat > "$tmp/nginx.conf" <<EOF
worker_processes 1;
error_log $tmp/nginx.err info;
pid $tmp/nginx.pid;
events { worker_connections 64; }
http {
	access_log off;
	client_body_temp_path $tmp/client;
	proxy_temp_path $tmp/proxy;
	limit_req_zone \$binary_remote_addr zone=nomad:1m rate=30r/s;
	limit_req_zone \$binary_remote_addr zone=nomadlogin:1m rate=10r/s;
	map \$http_upgrade \$connection_upgrade { default upgrade; '' close; }
	server {
		listen 127.0.0.1:18443 ssl;
		ssl_certificate $tmp/cert.pem;
		ssl_certificate_key $tmp/key.pem;
		location = /cyberdeck-check {
			internal;
			proxy_pass http://unix:$tmp/auth.sock:/check;
			proxy_pass_request_body off;
			proxy_set_header Content-Length "";
			proxy_set_header Cookie \$http_cookie;
		}
		location /cyberdeck-login {
			limit_req zone=nomadlogin burst=5 nodelay;
			proxy_pass http://unix:$tmp/auth.sock:/cyberdeck-login;
		}
		location @cyberdeck_login { return 302 /cyberdeck-login?next=\$request_uri; }
		location / {
			limit_req zone=nomad burst=20 nodelay;
			auth_request /cyberdeck-check;
			auth_request_set \$cyberdeck_user \$upstream_http_x_cyberdeck_user;
			error_page 401 = @cyberdeck_login;
			proxy_intercept_errors off;
			proxy_pass http://127.0.0.1:18080;
			proxy_http_version 1.1;
			proxy_set_header Host \$host;
			proxy_set_header Upgrade \$http_upgrade;
			proxy_set_header Connection \$connection_upgrade;
			proxy_set_header Authorization \$http_authorization;
			proxy_set_header X-Cyberdeck-Email "\$cyberdeck_user@cyberdeck.local";
			proxy_set_header X-Cyberdeck-Name "\$cyberdeck_user";
		}
	}
}
EOF
mkdir -p "$tmp/client" "$tmp/proxy"
nginx -c "$tmp/nginx.conf" -g 'daemon off;' >"$tmp/nginx.out" 2>&1 &
nginx_pid=$!
i=0
while ! curl -ksS -o /dev/null --max-time 1 https://127.0.0.1:18443/cyberdeck-login 2>/dev/null; do
	i=$((i + 1))
	if [ "$i" -gt 50 ]; then
		echo 'nginx did not start' >&2
		cat "$tmp/nginx.err" "$tmp/nginx.out" >&2 || true
		exit 1
	fi
	sleep 0.05
done

base=https://127.0.0.1:18443
code=$(curl -ksS -o /dev/null -D - --max-time 5 -H 'Authorization: Bearer tok123' "$base/api/config" | awk 'BEGIN{c=""} /^HTTP/{c=$2} END{print c}')
test "$code" = 302
: > "$tmp/upstream.log"
curl -ksS -c "$tmp/jar" -o /dev/null -D "$tmp/login.hdr" --max-time 5 \
	-H 'Expect:' \
	-H 'Content-Type: application/x-www-form-urlencoded' \
	--data 'username=alice&password=secret&next=/' \
	"$base/cyberdeck-login"
grep -q 'HttpOnly' "$tmp/login.hdr"
grep -q 'Secure' "$tmp/login.hdr"
curl -ksS -b "$tmp/jar" -o /dev/null -D "$tmp/page.hdr" --max-time 5 "$base/"
grep -q '200' "$tmp/page.hdr"
curl -ksS -b "$tmp/jar" -o /dev/null -D "$tmp/api.hdr" --max-time 5 -H 'Authorization: Bearer tok123' "$base/api/config" >/dev/null 2>&1 || true
curl -ksS -b "$tmp/jar" -D "$tmp/ws.hdr" -o /dev/null --max-time 5 \
	-H 'Connection: Upgrade' -H 'Upgrade: websocket' \
	-H 'Sec-WebSocket-Version: 13' -H 'Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==' \
	-H 'Authorization: Bearer tok123' \
	"$base/ws/socket" >/dev/null 2>&1 || true
grep -q '101' "$tmp/ws.hdr"
python3 - "$tmp/upstream.log" <<'PY'
import json, sys
rows = [json.loads(line) for line in open(sys.argv[1]) if line.strip()]
page = next(r for r in rows if r['path'] == '/')
api = next(r for r in rows if r['path'] == '/api/config')
ws = next(r for r in rows if r['path'] == '/ws/socket')
assert page['email'] == 'alice@cyberdeck.local', page
assert page['name'] == 'alice', page
assert page['auth'] in ('', None)
assert api['email'] == 'alice@cyberdeck.local', api
assert api['auth'] == 'Bearer tok123', api
assert ws['upgrade'] == 'websocket', ws
assert ws['email'] == 'alice@cyberdeck.local', ws
assert ws['auth'] == 'Bearer tok123', ws
print('PASS nomad gate flow')
PY
