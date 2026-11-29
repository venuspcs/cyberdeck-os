#!/bin/bash
# Optional: lets AIME's mouse/keyboard Control work in native Wayland windows (via ydotool). AIME itself never uses root and never runs this for you.
#   1) once, as root (a single password prompt):   pkexec bash scripts/setup-wayland-control.sh --root
#         installs the ydotool package if missing and adds a udev rule that gives /dev/uinput to the logged-in desktop user (uaccess, no group changes)
#   2) then as yourself (no password):             bash scripts/setup-wayland-control.sh
#         installs and starts a per-user ydotoold service whose socket only you can use ($XDG_RUNTIME_DIR/.ydotool_socket)
#   Undo:  pkexec bash scripts/setup-wayland-control.sh --remove-root   and   bash scripts/setup-wayland-control.sh --remove
# Note: this lets programs running as you create virtual input devices (that is what ydotool is). AIME still asks you before every single action.
set -e
RULE=/etc/udev/rules.d/60-aime-uinput.rules
UNIT="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/aime-ydotoold.service"
case "$1" in
  --root)
    [ "$(id -u)" = 0 ] || { echo "run this part with: pkexec bash $0 --root"; exit 1; }
    command -v ydotoold >/dev/null || DEBIAN_FRONTEND=noninteractive apt-get install -y ydotool
    printf '# AIME: allow the logged-in desktop user to create virtual input devices (ydotool)\nKERNEL=="uinput", SUBSYSTEM=="misc", OPTIONS+="static_node=uinput", TAG+="uaccess"\n' > "$RULE"
    chmod 644 "$RULE"; modprobe uinput 2>/dev/null || true
    udevadm control --reload-rules; udevadm trigger --subsystem-match=misc --sysname-match=uinput --action=add
    echo "root part done: $RULE written, ydotool $(command -v ydotoold >/dev/null && echo installed)";;
  --remove-root)
    [ "$(id -u)" = 0 ] || { echo "run: pkexec bash $0 --remove-root"; exit 1; }
    rm -f "$RULE"; udevadm control --reload-rules; udevadm trigger --subsystem-match=misc --sysname-match=uinput --action=add; echo "udev rule removed (the ydotool package is left installed)";;
  --remove)
    systemctl --user disable --now aime-ydotoold.service 2>/dev/null || true; rm -f "$UNIT"; systemctl --user unmask ydotool.service 2>/dev/null || true; systemctl --user daemon-reload; echo "user service removed";;
  "")
    [ "$(id -u)" != 0 ] || { echo "run this part as your normal user, not root"; exit 1; }
    YD=$(command -v ydotoold) || { echo "ydotoold is not installed: run the --root part first"; exit 1; }
    [ -w /dev/uinput ] || echo "warning: /dev/uinput is not writable for you yet (the udev rule may need a re-login)"
    mkdir -p "$(dirname "$UNIT")"
    cat > "$UNIT" <<UNIT
[Unit]
Description=ydotool daemon for AIME Control (your user only)
[Service]
ExecStart=$YD --socket-path=%t/.ydotool_socket --socket-perm=0600
Restart=on-failure
NoNewPrivileges=true
[Install]
WantedBy=default.target
UNIT
    systemctl --user mask ydotool.service 2>/dev/null || true      # the distro's own unit would start a second daemon on the same socket
    systemctl --user daemon-reload; systemctl --user enable --now aime-ydotoold.service
    sleep 1; systemctl --user is-active aime-ydotoold.service && echo "ydotoold running; socket: ${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/.ydotool_socket";;
  *) sed -n 2,9p "$0"; exit 2;;
esac
