#!/bin/sh
# GUI and daemon only. The agent sandbox still cannot run flatpak-spawn --host.
# `command` is a shell builtin, so the probe has to run inside sh -c.
spawn=${AIME_FLATPAK_SPAWN:-/app/bin/flatpak-spawn}
bin=$("$spawn" --host sh -c 'command -v qdbus6 || command -v /usr/lib/qt6/bin/qdbus || command -v /usr/lib/x86_64-linux-gnu/qt6/bin/qdbus || command -v qdbus-qt6 || command -v qdbus')
if [ -z "$bin" ]; then
  echo "host has no qdbus6" >&2
  exit 127
fi
exec "$spawn" --host "$bin" "$@"
