#!/usr/bin/env python3
"""Build the Cyberdeck OS circuit theme art from the veteranprepper.org circuit background.

Source: source-circuit-1800x1600.jpg (the blog's circuit-board background, 1800x1600).
Dark  = the source, center-cropped to cover each screen size (same as the earlier
        Beta 3.1 optional "site-background" assets).
Light = the same traces on a light blue-gray "paper" board: the trace strength comes
        from how much brighter each pixel is than the dark board, and each trace keeps
        its own hue (blue or copper), darkened so it reads on the light board.

Writes (relative to branding/):
  image/wallpapers/cyberdeck-circuit/metadata.json
  image/wallpapers/cyberdeck-circuit/contents/images/<WxH>.jpg        (Light)
  image/wallpapers/cyberdeck-circuit/contents/images_dark/<WxH>.jpg   (Dark)
  image/grub/background.png, image/desktop-base-theme/grub/grub-16x9.png, grub-4x3.png (Dark, 1024x768)
  image/plymouth/background.png                                        (Dark, 1920x1080)
  image/look-and-feel/org.cyberdeck.desktop/contents/splash/images/background.png (Dark, 1920x1080)
  splash-live-1024x768.png                                             (Dark, live ISO boot menu)

Run from anywhere: python3 branding/circuit/generate-circuit-theme.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
BRANDING = HERE.parent
IMAGE = BRANDING / "image"
SRC = HERE / "source-circuit-1800x1600.jpg"

SIZES = [
    (1280, 800),    # Getac F110
    (1366, 768),
    (1600, 900),
    (1920, 1080),   # Getac / Rig
    (1920, 1200),   # Cyberdeck (16:10)
    (2560, 1440),
    (2560, 1600),
    (2880, 1800),
    (3200, 2000),   # Cyberdeck native panel
    (3440, 1440),
    (3840, 2160),   # Rig 4K
    (1080, 1920),   # portrait
]

JPEG_OPTS = dict(quality=90, optimize=True, subsampling=0, progressive=False)

# Light board and trace strength (variant "F" of the design pass).
LIGHT_PAPER = (0.93, 0.94, 0.95)
LIGHT_TRACE_DARK = 0.55
LIGHT_GAMMA = 0.55
LIGHT_SATURATION = 2.2


def cover_crop(im: Image.Image, width: int, height: int) -> Image.Image:
    src_w, src_h = im.size
    scale = max(width / src_w, height / src_h)
    new_w = max(width, int(round(src_w * scale)))
    new_h = max(height, int(round(src_h * scale)))
    resized = im.resize((new_w, new_h), Image.Resampling.LANCZOS)
    left = (new_w - width) // 2
    top = (new_h - height) // 2
    return resized.crop((left, top, left + width, top + height))


def light_variant(src: Image.Image) -> Image.Image:
    a = np.asarray(src.convert("RGB")).astype(np.float32) / 255.0
    lum = 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]
    board = np.percentile(lum, 50)
    high = np.percentile(lum, 99.9)
    strength = np.clip((lum - board) / (high - board), 0, 1)
    strength = np.power(strength, LIGHT_GAMMA)[..., None]
    chroma = a / (a.max(axis=2, keepdims=True) + 1e-6)
    gray = chroma.mean(axis=2, keepdims=True)
    chroma = np.clip(gray + (chroma - gray) * LIGHT_SATURATION, 0, 1)
    paper = np.array(LIGHT_PAPER, dtype=np.float32)
    out = paper * (1 - strength) + chroma * LIGHT_TRACE_DARK * strength
    return Image.fromarray((np.clip(out, 0, 1) * 255).round().astype(np.uint8))


def save_jpeg(im: Image.Image, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    im.convert("RGB").save(path, "JPEG", **JPEG_OPTS)


def save_png(im: Image.Image, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    im.convert("RGB").save(path, "PNG", optimize=True, compress_level=9)


METADATA = """{
    "KPlugin": {
        "Authors": [ { "Name": "Cyberdeck OS" } ],
        "Id": "cyberdeck-circuit",
        "License": "All rights reserved",
        "Name": "Cyberdeck Circuit"
    }
}
"""


def main() -> int:
    src = Image.open(SRC).convert("RGB")
    dark = src
    light = light_variant(src)
    pkg = IMAGE / "wallpapers" / "cyberdeck-circuit"
    (pkg / "metadata.json").parent.mkdir(parents=True, exist_ok=True)
    (pkg / "metadata.json").write_text(METADATA, encoding="utf-8")
    for w, h in SIZES:
        save_jpeg(cover_crop(light, w, h), pkg / "contents" / "images" / f"{w}x{h}.jpg")
        save_jpeg(cover_crop(dark, w, h), pkg / "contents" / "images_dark" / f"{w}x{h}.jpg")
    grub = cover_crop(dark, 1024, 768)
    for dest in (
        IMAGE / "grub" / "background.png",
        IMAGE / "desktop-base-theme" / "grub" / "grub-16x9.png",
        IMAGE / "desktop-base-theme" / "grub" / "grub-4x3.png",
        HERE / "splash-live-1024x768.png",
    ):
        save_png(grub, dest)
    splash = cover_crop(dark, 1920, 1080)
    save_png(splash, IMAGE / "plymouth" / "background.png")
    save_png(splash, IMAGE / "look-and-feel" / "org.cyberdeck.desktop" / "contents" / "splash" / "images" / "background.png")
    print("circuit theme art written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
