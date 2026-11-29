#!/bin/bash
# Install AIME (daemon + native desktop app) for the current user. No sudo, no root, nothing system-wide.
set -e
SRC="$(cd "$(dirname "$0")/.." && pwd)"; OPT="$HOME/.local/opt/aime"; APP=io.github.venuspcs.AIME
[ "$(id -u)" = 0 ] && { echo "Refusing to install AIME as root."; exit 1; }
mkdir -p "$OPT" "$HOME/.local/share/applications" "$HOME/.config/systemd/user" "$HOME/.local/bin"
[ "$SRC" = "$OPT" ] || cp -r "$SRC"/. "$OPT"/
for d in "$OPT"/assets/icons/hicolor/*; do s=$(basename "$d"); mkdir -p "$HOME/.local/share/icons/hicolor/$s/apps"; cp "$d/apps/$APP.png" "$HOME/.local/share/icons/hicolor/$s/apps/"; done
cat > "$HOME/.local/share/applications/$APP.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=AIME
GenericName=Offline AI coding agent
Comment=Artificial Intelligent Machine Entity: local AI coding agent (Ollama + DeepSeek Harness)
Exec=/usr/bin/python3 $OPT/desktop/aime_gui.py
Icon=$APP
Terminal=false
Categories=Development;
Keywords=AI;LLM;agent;coding;Ollama;
StartupWMClass=$APP
StartupNotify=true
DESK
ln -sf "$OPT/desktop/aime_gui.py" "$HOME/.local/bin/aime-gui"; chmod +x "$OPT/desktop/aime_gui.py"
cp "$OPT/systemd/aime.service" "$HOME/.config/systemd/user/aime.service"
systemctl --user daemon-reload && systemctl --user enable aime >/dev/null 2>&1 && systemctl --user restart aime
command -v update-desktop-database >/dev/null && update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -t "$HOME/.local/share/icons/hicolor" 2>/dev/null || true
command -v kbuildsycoca6 >/dev/null && kbuildsycoca6 >/dev/null 2>&1 || true
echo "AIME installed for $USER (runs as your user, never root). Launch it from the app menu: AIME"
