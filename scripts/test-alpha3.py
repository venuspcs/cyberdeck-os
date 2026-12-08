#!/usr/bin/env python3
"""Clock and version checks for Alpha 3. No ISO required."""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "firstboot"))
import importlib.machinery
import importlib.util

theme_path = Path(__file__).resolve().parents[1] / "firstboot" / "cyberdeck-theme"
loader = importlib.machinery.SourceFileLoader("cyberdeck_theme", str(theme_path))
spec = importlib.util.spec_from_loader("cyberdeck_theme", loader)
theme = importlib.util.module_from_spec(spec)
loader.exec_module(theme)


def expect(cond, message):
    if not cond:
        raise SystemExit(message)


def main():
    # 9:00 AM and 9:00 PM are the times the tester checked, in 24-hour form.
    expect(theme.slot(9, 0) == "day", "09:00 must be Daybreak")
    expect(theme.slot(9, 24) == "day", "09:24 must be Daybreak")
    expect(theme.slot(21, 0) == "night", "21:00 must be Nightwatch")
    expect(theme.slot(21, 28) == "night", "21:28 must be Nightwatch")
    expect(theme.slot(6, 30) == "day", "06:30 is the start of Daybreak")
    expect(theme.slot(18, 29) == "day", "18:29 is still Daybreak")
    expect(theme.slot(18, 30) == "night", "18:30 is the start of Nightwatch")
    expect(theme.slot(3, 0) == "night", "03:00 is Nightwatch")

    # A light scheme keeps automatic day/night. The daemon's own BreezeDark
    # at night is not a user override. A dark scheme or dark global theme is.
    day = theme.theme_decision("BreezeLight", "org.kde.breeze.desktop", "", "", "on", "day")
    expect(day["auto"] == "on" and day["apply_scheme"] == "CyberdeckOSLight", "light theme stays on auto")
    expect(day["gtk"] == "light" and day["apply_wall"].endswith("cyberdeck-circuit/contents/images/3840x2160.jpg"), "day wallpaper is Light circuit")
    night = theme.theme_decision("BreezeDark", "org.kde.breeze.desktop", "BreezeDark", "org.kde.breeze.desktop", "on", "night")
    expect(night["auto"] == "on" and night["apply_scheme"] == "CyberdeckOSDark", "daemon night scheme is kept")
    expect(night["gtk"] == "dark", "night syncs GTK to dark")
    chosen = theme.theme_decision("BreezeDark", "org.kde.breeze.desktop", "BreezeLight", "org.kde.breeze.desktop", "on", "day")
    expect(chosen["auto"] == "off" and chosen["apply_scheme"] is None, "user dark scheme is not overwritten")
    expect(chosen["apply_wall"].endswith("cyberdeck-circuit/contents/images_dark/3840x2160.jpg") and chosen["gtk"] == "dark", "dark choice uses Dark circuit")
    again = theme.theme_decision("BreezeDark", "org.kde.breeze.desktop", "BreezeLight", "org.kde.breeze.desktop", "off", "day")
    expect(again["apply_wall"] is None and again["gtk"] is None, "dark choice is not reapplied every tick")
    look = theme.theme_decision("BreezeLight", "org.kde.breezedark.desktop", "BreezeLight", "org.kde.breeze.desktop", "on", "day")
    expect(look["auto"] == "off" and look["apply_scheme"] is None, "dark global theme stops auto")
    back = theme.theme_decision("BreezeLight", "org.kde.breeze.desktop", "BreezeLight", "org.kde.breezedark.desktop", "off", "day")
    expect(back["auto"] == "on" and back["apply_scheme"] == "CyberdeckOSLight", "light theme turns auto on")
    expect(back["gtk"] == "light", "return to light syncs GTK")

    theme_name, color_scheme, prefer = theme.gtk_appearance("dark")
    expect(theme_name == "Breeze-Dark" and color_scheme == "prefer-dark" and prefer == "1", "GTK dark names")
    theme_name, color_scheme, prefer = theme.gtk_appearance("light")
    expect(theme_name == "Breeze" and color_scheme == "default" and prefer == "0", "GTK light names")
    merged = theme.merge_gtk_ini("[Settings]\ngtk-font-name=Sans 10\ngtk-theme-name=Breeze\n", "Breeze-Dark", "1")
    expect("gtk-theme-name=Breeze-Dark" in merged and "gtk-application-prefer-dark-theme=1" in merged, "gtk ini dark")
    expect("gtk-font-name=Sans 10" in merged and "gtk-theme-name=Breeze\n" not in merged, "gtk ini keeps other keys")
    expect(theme.hidden_theme_override("[Desktop Entry]\nHidden=true\n"), "hidden override")
    expect(not theme.hidden_theme_override("[Desktop Entry]\nHidden=false\n"), "visible autostart stays")
    home = Path(os.environ.get("TMPDIR", "/tmp")) / "cyberdeck-theme-test"
    if home.exists():
        import shutil
        shutil.rmtree(home)
    desktop = home / ".config" / "autostart" / "cyberdeck-theme.desktop"
    desktop.parent.mkdir(parents=True)
    desktop.write_text("[Desktop Entry]\nHidden=true\n", encoding="utf-8")
    expect(theme.drop_hidden_theme_override(home), "hidden theme autostart removed")
    expect(not desktop.exists(), "override file is gone")

    os.environ["CYBERDECK_THEME_DRY"] = "1"
    os.environ["CYBERDECK_THEME_HOUR"] = "9"
    os.environ["CYBERDECK_THEME_MINUTE"] = "0"
    os.environ["CYBERDECK_THEME_ZONE"] = "America/Chicago"
    expect(theme.once() == "day", "dry run at 09:00 America/Chicago must be day")
    os.environ["CYBERDECK_THEME_HOUR"] = "21"
    os.environ["CYBERDECK_THEME_MINUTE"] = "28"
    expect(theme.once() == "night", "dry run at 21:28 America/Chicago must be night")

    root = Path(__file__).resolve().parents[1]
    version = (root / "version" / "cyberdeck-os.version").read_text(encoding="utf-8")
    expect("CYBERDECK_VERSION_ID=rc2" in version, "version id")
    expect('CYBERDECK_VERSION="Release Candidate 2"' in version, "version name")
    expect("CYBERDECK_BUILD=rc2" in version, "build number")
    os_release = (root / "branding" / "image" / "os-release").read_text(encoding="utf-8")
    expect("VERSION_ID=rc2" in os_release, "os-release id")
    expect("Release Candidate 2" in os_release, "os-release pretty")
    expect("SUPPORT_URL=" in os_release, "support url")
    expect("Version 1 (Alpha)" not in os_release, "old version string in os-release")
    identity = [
        root / "branding/image/os-release",
        root / "branding/image/issue",
        root / "branding/image/plymouth/cyberdeck.script",
        root / "installer/calamares/branding.desc",
        root / "branding/image/show.qml",
    ]
    blob = "\n".join(path.read_text(encoding="utf-8") for path in identity)
    expect("Version 1 (Alpha)" not in blob, "identity files still say Version 1 (Alpha)")
    expect("Release Candidate 2" in blob, "identity files missing Release Candidate 2")
    expect("Beta 1 (Plow)" not in blob, "identity files still say Beta 1")
    print("beta3 checks passed")


if __name__ == "__main__":
    main()
