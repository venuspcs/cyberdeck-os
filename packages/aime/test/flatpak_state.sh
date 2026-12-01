#!/bin/sh
# After the bundle is built: the app must read its own data and config.
# A host xdg-data/aime or xdg-config/aime mount would hide those directories.
set -eu
BUNDLE=${1:-AIME-beta2-x86_64.flatpak}
APP=io.github.venuspcs.AIME
if [ ! -f "$BUNDLE" ]; then
  echo "missing bundle: $BUNDLE" >&2
  exit 1
fi
if [ -z "${DBUS_SESSION_BUS_ADDRESS:-}" ] && command -v dbus-launch >/dev/null 2>&1; then
  eval "$(dbus-launch --sh-syntax)"
fi
flatpak install -y --user --noninteractive "$BUNDLE"
perms=$(flatpak info --user --show-permissions "$APP")
printf '%s\n' "$perms"
if ! printf '%s\n' "$perms" | grep -q 'org.freedesktop.portal.Flatpak'; then
  echo 'the Flatpak portal talk name is missing' >&2
  exit 1
fi
if printf '%s\n' "$perms" | grep -E 'org\.freedesktop\.Flatpak(=|$)' | grep -v portal >/dev/null; then
  echo 'host flatpak-spawn talk name must not be granted' >&2
  exit 1
fi
if ! printf '%s\n' "$perms" | grep -q 'fallback-x11'; then
  echo 'X11 fallback socket is missing' >&2
  exit 1
fi
if ! printf '%s\n' "$perms" | grep -q 'ipc'; then
  echo 'ipc share is missing' >&2
  exit 1
fi
if printf '%s\n' "$perms" | grep -E 'xdg-(data|config)/aime'; then
  echo 'host aime directory is mounted over the app directory' >&2
  exit 1
fi

# Different contents on the host. A shadow mount would return these.
mkdir -p "$HOME/.local/share/aime/tools" "$HOME/.config/aime"
printf '%s\n' '{"freevideo-app":{"id":"freevideo-app","kind":"freevideo","version":"host-shadow"}}' > "$HOME/.local/share/aime/tools/installed.json"
printf '%s\n' 'host-shadow' > "$HOME/.config/aime/marker.txt"

data="$HOME/.var/app/$APP/data/aime/tools"
cfg="$HOME/.var/app/$APP/config/aime"
mkdir -p "$data" "$cfg"
printf '%s\n' '{"freevideo-app":{"id":"freevideo-app","kind":"freevideo","version":"0.6.19"}}' > "$data/installed.json"
printf '%s\n' 'app-config' > "$cfg/marker.txt"

flatpak run --user --command=python3 "$APP" -c '
import os, sys
sys.path.insert(0, "/app/lib/aime/desktop")
from local_ai.install import _state_file, load_state
app = "io.github.venuspcs.AIME"
home = os.path.expanduser("~")
data_root = os.path.join(home, ".var", "app", app, "data")
p = os.path.realpath(_state_file())
print("state", p)
if not p.startswith(data_root + os.sep):
    raise SystemExit("state file is not under the app data dir: " + p)
st = load_state()
ver = (st.get("freevideo-app") or {}).get("version")
print("version", ver)
if ver != "0.6.19":
    raise SystemExit("seeded installed.json was not read back: " + repr(st))
cfg = os.environ.get("XDG_CONFIG_HOME") or ""
print("config", cfg)
text = open(os.path.join(cfg, "aime", "marker.txt")).read().strip()
print("marker", text)
if "/.var/app/" + app + "/config" not in cfg or text != "app-config":
    raise SystemExit("host config shadowed the app config: " + cfg + " " + text)
print("PASS flatpak state")
'
echo 'checking build id'
build_id=$(flatpak run --user --command=cat "$APP" /app/lib/aime/BUILD | tr -d '[:space:]')
printf '%s\n' "$build_id"
printf '%s\n' "$build_id" | grep -Eq '^[0-9a-f]{7}$' || {
  echo 'BUILD is missing from the bundle or is not a short commit' >&2
  exit 1
}
echo 'checking bundled dsh and rea'
# The bin scripts use env node. The Flatpak command does not inherit aime-launch's PATH,
# so point node at the SDK copy the build installed under /app/node.
flatpak run --user --command=/app/node/bin/node "$APP" /app/lib/aime/node_modules/.bin/dsh --version
flatpak run --user --command=/app/node/bin/node "$APP" /app/lib/aime/node_modules/.bin/rea --version \
  || flatpak run --user --command=/app/node/bin/node "$APP" /app/lib/aime/node_modules/.bin/rea --help
