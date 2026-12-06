# Cyberdeck OS Beta 3.2 (pre-release)

This is a **pre-release** for hardware testing. It has been built and checked in CI only and has not been tested on real hardware. [Beta 3.1](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.1-beta3.1), `v0.6.1-beta3.1`, stays available as the previous pre-release.

Nothing here has been tested on real hardware. Do not treat boot, Secure Boot, graphics (including NVIDIA and the nouveau entry), touch, sound, or the new installer pages as confirmed.

## What changed

- Bug fixes from a clean Beta 3.1 install on an ASUS Vivobook S16 (see `CHANGELOG.md`, Beta 3.2 items 1-12): installer network prompt, Artex and Project Nomad installer choices, newest AIME release in Full, signed shim and GRUB on the USB, Discover update defaults.
- New optional installer pages: Gamer (Steam with steam-devices, Heroic, Lutris, Bottles, Cartridges, itch, Windows game launchers through Lutris), AI Tools (Node.js), Windows apps (Bottles), Phone Link (KDE Connect), Ham (CHIRP-next), Utilities (balenaEtcher), Creative / Media, and Minimal or Max Everything presets. Nothing is preselected. The apps download on first boot with a network, not from the ISO.
- A **Live (nouveau, Secure Boot)** boot entry for NVIDIA machines where the proprietary driver cannot load. The default stays kernel 6.12 with NVIDIA 550.
- Full adds LibreOffice's Plasma controls. The default sound theme is Oxygen. The touchpad turns off while a mouse is connected.

## Images

Download every part and `SHA256SUMS` from [v0.6.2-beta3.2](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.2-beta3.2).

- Lite: `cyberdeck-os-amd64-lite.hybrid.iso.part-*`
- Full: `cyberdeck-os-amd64-full.hybrid.iso.part-*`

Join a set with `cat cyberdeck-os-amd64-full.hybrid.iso.part-* > cyberdeck-os-amd64-full.hybrid.iso` (use `lite` for the other image). Then `sha256sum -c --ignore-missing SHA256SUMS`. `--ignore-missing` is there because `SHA256SUMS` lists both images. Every line you have should say `OK`. Do not write the USB if a line says `FAILED`.

Joined checksums:

- Full: `c5f93c57a5febcc4f4b75bc46147f263927cb5f61b56c6145f4c0d9146fd93aa`
- Lite: `6fac7f9e8c053fe10af5ac19e5c532cf08ec921574d14732487e927abab89a26`

## Before you write a USB

The hardware checklist for this build is in `docs/BETA3.2.md` in this tag. Every line on it is marked not tested.

Publishing a newer keyring to the public Cyberdeck apt repository still needs the signing key, which is not in this pre-release.

This document is licensed under [CC BY 4.0](../../LICENSE-docs).
