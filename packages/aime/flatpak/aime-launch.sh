#!/bin/sh
# Flatpak entry point: start the AIME service if it isn't running, then open the desktop window.
export PATH=/app/node/bin:/app/bin:$PATH
# Chromium's own sandbox cannot nest inside the Flatpak sandbox. The app still runs as the user.
if [ "$AIME_FLATPAK" = 1 ]; then export QTWEBENGINE_DISABLE_SANDBOX=1; fi
PORT="${AIME_PORT:-8765}"
LOG="${XDG_STATE_HOME:-$HOME/.local/state}/aime.log"; mkdir -p "$(dirname "$LOG")"
if ! curl -sf "http://127.0.0.1:$PORT/api/status" >/dev/null 2>&1; then
  node /app/lib/aime/src/server.mjs >>"$LOG" 2>&1 &
  for i in 1 2 3 4 5 6 7 8 9 10; do curl -sf "http://127.0.0.1:$PORT/api/status" >/dev/null 2>&1 && break; sleep 0.5; done
fi
[ "$1" = "--daemon" ] && wait
exec python3 /app/lib/aime/desktop/aime_gui.py "$@"
