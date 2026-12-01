#!/bin/sh
# GUI and daemon only. Talks to the host session bus. The agent sandbox still cannot run flatpak-spawn --host.
if /app/bin/flatpak-spawn --host command -v qdbus6 >/dev/null 2>&1; then
  exec /app/bin/flatpak-spawn --host qdbus6 "$@"
fi
exec /app/bin/flatpak-spawn --host qdbus "$@"
