#!/bin/bash
# Applies the AIME HUD theme to the Open WebUI container (custom.css + VT323 font). Makes a backup first.
# NOTE: needs permission to use docker (it is NOT run by AIME; AIME never uses root). Run it yourself, either as a user who may use docker:
#   bash apply-theme.sh
#   bash apply-theme.sh --restore
# or with one password prompt:  pkexec bash apply-theme.sh   (backups still go to YOUR home and stay owned by you)
set -e
if [ "$(id -u)" = 0 ] && [ -n "$PKEXEC_UID" ]; then USER_HOME="$(getent passwd "$PKEXEC_UID" | cut -d: -f6)"; else USER_HOME="$HOME"; fi
C="${OPENWEBUI_CONTAINER:-$(docker ps --format '{{.Names}} {{.Image}}' 2>/dev/null | awk '/open-webui/{print $1; exit}')}"; C="${C:-open-webui}"
HERE="$(cd "$(dirname "$0")" && pwd)"; BK="${AIME_BACKUPS:-$USER_HOME/.local/share/aime/backups}/openwebui-theme"
STATIC=/app/backend/open_webui/static
mkdir -p "$BK"; [ -z "$PKEXEC_UID" ] || chown -R "$PKEXEC_UID" "$(dirname "$BK")" 2>/dev/null || true
if [ "$1" = "--restore" ]; then
  if [ ! -f "$BK/custom.css" ]; then echo "no backup found in $BK"; exit 1; fi
  docker cp "$BK/custom.css" "$C:$STATIC/custom.css"
  echo "restored original custom.css"
  exit 0
fi
[ -f "$BK/custom.css" ] || docker cp "$C:$STATIC/custom.css" "$BK/custom.css" 2>/dev/null || : > "$BK/custom.css"
docker cp "$HERE/custom.css" "$C:$STATIC/custom.css"
docker cp "$HERE/../assets/fonts/VT323-Regular.ttf" "$C:$STATIC/VT323-Regular.ttf"
[ -z "$PKEXEC_UID" ] || chown -R "$PKEXEC_UID" "$(dirname "$BK")" 2>/dev/null || true
echo "container: $C"
echo "AIME theme applied (backup: $BK). Hard-refresh Open WebUI (Ctrl+Shift+R)."
echo "Open WebUI rebuilds this directory on restart, so run this script again after a restart or recreate."
