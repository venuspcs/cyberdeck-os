#!/usr/bin/env python3
# Ask for the Artex testing warning, then record Extras choices on the target.
import os
import subprocess
from pathlib import Path

import libcalamares


WARNING = "For Testing Purposes Only - use only on your own hardware and network"


def run():
    gs = libcalamares.globalstorage
    raw = gs.value("packagechooser_packagechooser") or ""
    if isinstance(raw, (list, tuple)):
        items = [str(part).strip() for part in raw if str(part).strip()]
    else:
        items = [part.strip() for part in str(raw).replace(" ", ",").split(",") if part.strip()]
    ack = "no"
    if "artex" in items and (
        os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY") or os.environ.get("XDG_RUNTIME_DIR")
    ):
        result = subprocess.run(
            ["kdialog", "--warningyesno", WARNING, "--title", "Artex"],
            check=False,
        )
        if result.returncode == 0:
            ack = "yes"
    encoded = subprocess.run(
        [
            "/usr/bin/cyberdeck-installer-extras",
            "encode",
            "--selection",
            ",".join(items),
            "--ack",
            ack,
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    root = gs.value("rootMountPoint") or ""
    dest = Path(root) / "etc" / "cyberdeck"
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "installer-extras.conf").write_text(encoded.stdout, encoding="utf-8")
    return None
