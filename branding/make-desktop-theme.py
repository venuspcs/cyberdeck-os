#!/usr/bin/env python3
"""Build the Cyberdeck desktop-base theme and vendor emblems from logo.png."""

import shutil
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent
IMAGE = ROOT / "image"
LOGO = IMAGE / "logo.png"
GRUB = IMAGE / "grub" / "background.png"
THEME = IMAGE / "desktop-base-theme"
WALL = "/usr/share/wallpapers/cyberdeck/daybreak.jpg"

SVG = """<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
  <image href="{href}" width="{w}" height="{h}" preserveAspectRatio="xMidYMid slice"/>
</svg>
"""

META = """{
    "KPlugin": {
        "Authors": [ { "Name": "Cyberdeck OS" } ],
        "Id": "cyberdeck-%s",
        "License": "CC-BY-SA-4.0",
        "Name": "Cyberdeck OS"
    }
}
"""


def write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def wallpaper_package(name: str):
    base = THEME / name
    write(base / "metadata.json", META % name)
    write(
        base / "gnome-background.xml",
        """<?xml version="1.0"?>
<background><static><duration>8640000.0</duration><file><size width="1920" height="1080">%s</size></file></static></background>
"""
        % WALL,
    )
    write(base / "contents" / "images" / "1920x1080.svg", SVG.format(w=1920, h=1080, href=WALL))


def emblems():
    im = Image.open(LOGO).convert("RGBA")
    out = IMAGE / "vendor-logos"
    em = IMAGE / "emblems"
    out.mkdir(parents=True, exist_ok=True)
    em.mkdir(parents=True, exist_ok=True)
    for n in (64, 128, 256):
        sized = im.resize((n, n), Image.Resampling.LANCZOS)
        sized.save(out / f"logo-{n}.png")
        sized.save(out / f"logo-text-{n}.png")
        sized.save(out / f"logo-text-version-{n}.png")
        sized.save(em / f"emblem-cyberdeck-{n}.png")
        sized.save(em / f"emblem-cyberdeck-symbolic-{n}.png")
        sized.save(em / f"emblem-cyberdeck-white-{n}.png")
    svg = """<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256">
  <rect width="256" height="256" rx="32" fill="#101418"/>
  <circle cx="128" cy="128" r="72" fill="#8fd0c6"/>
</svg>
"""
    for name in ("logo.svg", "logo-text.svg", "logo-text-version.svg"):
        write(out / name, svg)
    for name in ("emblem-cyberdeck.svg", "emblem-cyberdeck-symbolic.svg", "emblem-cyberdeck-white.svg"):
        write(em / name, svg)
    sized = im.resize((256, 256), Image.Resampling.LANCZOS)
    preview = IMAGE / "look-and-feel" / "org.cyberdeck.desktop" / "contents" / "previews"
    preview.mkdir(parents=True, exist_ok=True)
    sized.save(preview / "preview.png")


def main():
    wallpaper_package("wallpaper")
    wallpaper_package("lockscreen")
    write(THEME / "login" / "background.svg", SVG.format(w=1920, h=1080, href=WALL))
    write(THEME / "login" / "background-nologo.svg", SVG.format(w=1920, h=1080, href=WALL))
    grub = THEME / "grub"
    grub.mkdir(parents=True, exist_ok=True)
    if GRUB.is_file():
        shutil.copyfile(GRUB, grub / "grub-16x9.png")
        shutil.copyfile(GRUB, grub / "grub-4x3.png")
    write(
        grub / "grub_background.sh",
        "WALLPAPER=/usr/share/images/desktop-base/desktop-grub.png\n"
        "COLOR_NORMAL=white/black\n"
        "COLOR_HIGHLIGHT=black/white\n",
    )
    link = THEME / "plymouth"
    if link.is_symlink() or link.exists():
        link.unlink()
    link.symlink_to("../../plymouth/themes/cyberdeck")
    emblems()
    lnf = IMAGE / "look-and-feel" / "org.cyberdeck.desktop"
    write(
        lnf / "metadata.json",
        """{
    "KPackageStructure": "Plasma/LookAndFeel",
    "KPlugin": {
        "Authors": [ { "Name": "Cyberdeck OS" } ],
        "Id": "org.cyberdeck.desktop",
        "License": "GPLv2+",
        "Name": "Cyberdeck OS",
        "Website": "https://github.com/venuspcs/cyberdeck-os"
    }
}
""",
    )
    write(
        lnf / "contents" / "defaults",
        """[kdeglobals][KDE]
LookAndFeelPackage=org.cyberdeck.desktop
widgetStyle=Breeze

[kdeglobals][General]
ColorScheme=BreezeLight

[kdeglobals][Icons]
Theme=breeze

[plasmarc][Theme]
name=breeze-light

[Wallpaper]
Image=/usr/share/wallpapers/cyberdeck/daybreak.jpg

[kcminputrc][Mouse]
cursorTheme=breeze_cursors

[kwinrc][org.kde.kdecoration2]
library=org.kde.breeze
theme=Breeze

[KSplash]
Theme=org.kde.Breeze

[kdeglobals][Sounds]
Theme=ocean
Enable=true
""",
    )
    write(
        lnf / "contents" / "layouts" / "org.kde.plasma.desktop-layout.js",
        """loadTemplate("org.kde.plasma.desktop.defaultPanel")

var desktopsArray = desktopsForActivity(currentActivity());
for (var j = 0; j < desktopsArray.length; j++) {
    desktopsArray[j].wallpaperPlugin = "org.kde.image";
}
""",
    )
    print("desktop theme", THEME)


if __name__ == "__main__":
    main()
