# Cyberdeck OS Beta 3.1 (pre-release)

This is a **pre-release** for hardware testing. It has been tested in QEMU only and has not been tested on real hardware. [Beta 3 (Scythe)](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.0-beta3), `v0.6.0-beta3`, stays available as the previous stable beta.

Nothing here has been tested on real hardware. Do not treat boot, touch, graphics, sound, rotation, or shutdown as confirmed.

## Images

Download every part and `SHA256SUMS` from [v0.6.1-beta3.1](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.1-beta3.1).

- Lite: `cyberdeck-os-amd64-lite.hybrid.iso.part-aa` (a single part, because Lite is under 1900M)
- Full: `cyberdeck-os-amd64-full.hybrid.iso.part-aa` through `part-ad`

Join a set with `cat cyberdeck-os-amd64-lite.hybrid.iso.part-* > cyberdeck-os-amd64-lite.hybrid.iso` (use `full` for the other image). Then `sha256sum -c --ignore-missing SHA256SUMS`. `--ignore-missing` is there because `SHA256SUMS` lists both images.

Joined checksums:

- Full: `7068e62224d9482b4a649fbf28e02b37015a4070b01fd33f584353fae68569d2`
- Lite: `641705913f41b08d7144bf2bcb6d5effa57ebeb8e4a4006a59b146454ceaf70a`

## Before you write a USB

The checklist for the Getac F110 G5, the Vivobook S16, and the NVIDIA RTX 3060 Ti desktop on HDMI is in `docs/BETA3.1.md` in this tag. Work through that list and write down what failed.

The image installs the Cyberdeck apt repository by the `cyberdeck-archive-keyring` package. It does not ask you to replace a source file. Publishing a newer keyring to the public apt repository still needs the signing key, which is not in this pre-release.

Arduino IDE 2, arduino-cli, PlatformIO, and ufbt are upstream builds with licenses that allow redistribution (AGPL-3.0, GPL-3.0, Apache-2.0, and GPL-3.0). qFlipper, avrdude, esptool, the serial monitors, and Flipper One's `rockusb` host tool come from Debian. The on-device Flipper OS installer is not in the ISO.

Optional wallpapers and optional GRUB, Plymouth, and login art are included. The previous defaults are unchanged, and that art is untested on hardware.
