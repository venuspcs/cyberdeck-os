#!/bin/sh
# Flatpak entry point: start the AIME service if it isn't running, then open the desktop window.
# A previous install can still be listening after an update. Replace it when the build id differs.
export PATH=/app/node/bin:/app/bin:$PATH
# Qt WebEngine keeps its own sandbox. Do not turn it off.
PORT="${AIME_PORT:-8765}"
aime_token() { cat "${XDG_RUNTIME_DIR:-/tmp}/aime/api-token" 2>/dev/null || true; }
LOG="${XDG_STATE_HOME:-$HOME/.local/state}/aime.log"; mkdir -p "$(dirname "$LOG")"
# Bring host settings across before the server reads them. No xdg-config/aime mount:
# that would hide this install's own config directory.
PYTHONPATH=/app/lib/aime/desktop python3 -c 'from local_ai.install import migrate_shadowed_host_config; migrate_shadowed_host_config()' || true
WARN="${XDG_STATE_HOME:-$HOME/.local/state}/aime-port-foreign.txt"
rm -f "$WARN"
PYTHONPATH=/app/lib/aime/desktop python3 -c '
import os, urllib.request
from service_build import host_port_conflict, write_port_warning, ensure_matching_backend, local_build, stop_listeners
port = int(os.environ.get("AIME_PORT", "8765"))
note = host_port_conflict(port)
if note:
    write_port_warning(note)
    raise SystemExit(2)
def fetch():
    tok = open(os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "aime", "api-token"), encoding="utf-8").read().strip()
    req = urllib.request.Request("http://127.0.0.1:%s/api/status" % port, headers={"Authorization": "Bearer " + tok})
    with urllib.request.urlopen(req, timeout=2) as r:
        import json
        return json.loads(r.read().decode() or "{}")
ensure_matching_backend(local_build(), fetch, lambda: stop_listeners(port, skip_host=True), lambda: None, sleep=lambda _s: None)
'
case $? in
  2) FOREIGN=1 ;;
esac
if [ "${FOREIGN:-0}" = 1 ]; then
  echo "A non-Flatpak AIME already holds port $PORT. Not replacing it." >>"$LOG"
  if [ "$1" = "--daemon" ]; then
    exit 0
  fi
fi
if [ "${FOREIGN:-0}" != 1 ] && ! curl -sf -H "Authorization: Bearer $(aime_token)" "http://127.0.0.1:$PORT/api/status" >/dev/null 2>&1; then
  node /app/lib/aime/src/server.mjs >>"$LOG" 2>&1 &
  for i in 1 2 3 4 5 6 7 8 9 10; do curl -sf -H "Authorization: Bearer $(aime_token)" "http://127.0.0.1:$PORT/api/status" >/dev/null 2>&1 && break; sleep 0.5; done
fi
if [ "$1" = "--daemon" ]; then
  while curl -sf -H "Authorization: Bearer $(aime_token)" "http://127.0.0.1:$PORT/api/status" >/dev/null 2>&1; do
    sleep 5
  done
  exit 1
fi
exec python3 /app/lib/aime/desktop/aime_gui.py "$@"
