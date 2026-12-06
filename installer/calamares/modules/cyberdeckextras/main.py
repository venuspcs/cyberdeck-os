#!/usr/bin/env python3
# Ask for the Artex testing warning, then record Extras choices on the target.
# This module must load with no network. Git, apt, and containers are not
# used here. Those installs are skipped until a later step has a network.
import os
import subprocess
from pathlib import Path

import libcalamares


WARNING = "For Testing Purposes Only - use only on your own hardware and network"

# One globalstorage key per packagechooser instance. The unnamed Extras
# page is packagechooser_packagechooser (Artex and Project Nomad).
# packagechooser@gamer stores packagechooser_gamer, and the same for
# every other section page. Calamares builds the key as
# "packagechooser_" + InstanceKey.id() (make_gs_key in
# src/modules/packagechooser/Config.cpp, read Dec 5, 2026). Not yet
# confirmed in a QEMU install run.
SECTION_KEYS = [
    "packagechooser_gamer",
    "packagechooser_aitools",
    "packagechooser_toolkit",
    "packagechooser_windows",
    "packagechooser_phone",
    "packagechooser_ham",
    "packagechooser_utilities",
    "packagechooser_creative",
    "packagechooser_presets",
]


def _items(raw):
    if isinstance(raw, (list, tuple)):
        return [str(part).strip() for part in raw if str(part).strip()]
    return [part.strip() for part in str(raw or "").replace(" ", ",").split(",") if part.strip()]


def _online():
    try:
        result = subprocess.run(
            ["nmcli", "networking", "connectivity"],
            check=False,
            capture_output=True,
            text=True,
            timeout=8,
        )
        if (result.stdout or "").strip() == "full":
            return True
    except (OSError, subprocess.TimeoutExpired):
        pass
    try:
        result = subprocess.run(
            ["curl", "-fsS", "--max-time", "8", "-o", os.devnull, "http://deb.debian.org/debian/"],
            check=False,
            timeout=12,
        )
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _warn(text):
    try:
        libcalamares.utils.warning(text)
    except Exception:
        pass


def _record():
    gs = libcalamares.globalstorage
    items = _items(gs.value("packagechooser_packagechooser") or "")
    for key in SECTION_KEYS:
        items.extend(_items(gs.value(key) or ""))
    # Keep the first copy of each id. Artex and Nomad stay in the same list;
    # encode splits them from the catalog ids.
    seen = []
    for item in items:
        if item not in seen:
            seen.append(item)
    items = seen
    ack = "no"
    display = os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY") or os.environ.get("XDG_RUNTIME_DIR")
    # The warning is local. The Artex download is not, and it is not done here.
    if "artex" in items and display:
        result = subprocess.run(
            ["kdialog", "--warningyesno", WARNING, "--title", "Artex"],
            check=False,
        )
        if result.returncode == 0:
            ack = "yes"
    if not _online():
        _warn("Offline. Network extras are skipped and can be installed after you connect.")
    encoded = subprocess.run(
        [
            "/usr/bin/cyberdeck-installer-extras",
            "encode",
            "--selection",
            ",".join(items),
            "--ack",
            ack,
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    if encoded.returncode != 0:
        _warn(encoded.stderr or "Could not encode the extras selection.")
        body = "artex=no\nnomad=no\nack=no\napps=\n"
    else:
        body = encoded.stdout
    root = gs.value("rootMountPoint") or ""
    dest = Path(root) / "etc" / "cyberdeck"
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "installer-extras.conf").write_text(body, encoding="utf-8")


def run():
    try:
        _record()
    except Exception as exc:
        _warn("cyberdeckextras continued: %s" % exc)
    return None
