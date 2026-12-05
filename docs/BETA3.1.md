# Cyberdeck OS Beta 3.1

Private test build. The tag is `v0.6.1-beta3.1`. The GitHub release stays a **draft**. It is not a public download. The public download is still [Beta 3 (Scythe)](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.0-beta3).

Nothing in this image has been tested on real hardware. QEMU is not a substitute. Do not treat a boot, a driver, touch, sound, rotation, or shutdown result as confirmed until the machines below have been tried.

## What the image changes

Both the Lite and Full AMD64 ISOs:

- Maliit is the KWin Wayland on-screen keyboard. SDDM uses Qt 6 Virtual Keyboard (`InputMethod=qtvirtualkeyboard`).
- The lock screen does not offer fingerprint or smartcard unlock unless that hardware is present.
- The Debian swirl avatar and the installer icon point at the Cyberdeck logo.
- `lm-sensors` is installed. GRUB waits 15 seconds and then boots the default entry. `memtest86+` is a boot entry.
- `cyberdeck-archive-keyring` 2026.12.05 is installed from the package, including the apt pin. The image does not write `cyberdeck.sources`.
- Shutdown stops waiting after 15 seconds. `docker.service` and `containerd.service` are exempt and get 90 seconds, so MySQL and Qdrant can finish. The image does not `docker compose stop` Nomad: that marks `unless-stopped` containers, and they then stay down after reboot. dockerd stops containers that are still running.
- The splash units no longer wait on Plymouth. Debian's wait unit has no timeout, and `plymouth quit` can sit forever even with its 20 second cap. Both are part of multi-user, so a splash that never answers holds the login screen. The image asks Plymouth to quit in the background and continues.
- `cyberdeck-theme` changes only the lock-screen wallpaper keys, so a custom lock timeout stays.
- `iio-sensor-proxy` is installed and started at boot. On a device with a touchscreen and an accelerometer, auto-rotate defaults to Always once per user. KDE's "only in tablet mode" default is left in place when those sensors are absent, and a later Never or Always choice is kept.
- Button and tablet tools: input-remapper, piper, ratbagd, solaar, and the KDE drawing-tablet page.
- The default user is in the `dialout` and `input` groups.
- The installer Extras step lists Artex (testing only, selected by default) and Project Nomad (optional). Artex installs only after the "For Testing Purposes Only" warning is accepted. Project Nomad does not start at login. The Open WebUI icon still appears only after Nomad is installed. Lite still includes Discover. The Calamares bootloader command list from Beta 3 is unchanged. Session restore stays off.
- Optional site-background and banner wallpapers, and optional GRUB, Plymouth, and SDDM art. The current Daybreak, Nightwatch, GRUB, Plymouth, and login defaults are unchanged.

## Tools and licenses

Installed from Debian 13: qFlipper and `/usr/lib/udev/rules.d/42-flipperzero.rules`, avrdude, esptool, tio, gtkterm, and `rockusb`.

`rockusb` is Flipper One's released Linux host tool (Debian's package, which is what Flipper's install notes tell a Debian PC to install). The Flipper OS installer that runs on the device is a per-build download. It is not stored in the ISO.

Installed from upstream builds during the image build, not committed as binaries:

| Tool | License | Source |
| --- | --- | --- |
| Arduino IDE 2.3.11 AppImage | AGPL-3.0 | Arduino's GitHub release |
| arduino-cli 1.6.0 | GPL-3.0 | Arduino's GitHub release |
| PlatformIO 6.2.0 | Apache-2.0 | PyPI |
| ufbt 0.2.6 | GPL-3.0 | PyPI |

The Debian `arduino` package is IDE 1.8, so it is not used as a stand-in for IDE 2.

AIME is not given root, sudo, or a new polkit rule. Lite keeps the download shortcut. The full image still carries the existing AIME 1.0.6 Flatpak from the AIME workflow.

## Apt repository

New installs get updates from `https://venuspcs.github.io/cyberdeck-os/apt` through the keyring package. Existing machines use [apt-repo.md](apt-repo.md).

`cyberdeck-archive-keyring` 2026.12.05 is built in this branch and is what the ISO installs. Publishing that version to the live repository needs the apt signing key. That key is not in this repository, and this change does not sign or publish the repository.

## Hardware test checklist

Try the draft ISO, not an older public image. Mark each line pass or fail. None of these are claimed to work yet.

### Getac F110 G5 (tablet)

- GRUB counts down about 15 seconds and boots the highlighted entry with no keyboard.
- The memtest86+ entry is on the menu (a keyboard is required to select it; GRUB does not take touch).
- Live session: touch hits the right place, and the on-screen keyboard appears in a text field.
- Calamares: touch and the on-screen keyboard work, including the Extras step. Artex is selected and labeled testing only. Declining the warning does not install it. Project Nomad is optional and does not start at login.
- SDDM: Qt virtual keyboard, Cyberdeck wallpaper, Cyberdeck logo instead of the Debian swirl.
- Lock screen: password only, unless a fingerprint reader or smartcard reader is actually attached. After changing the lock timeout, switching Daybreak and Nightwatch does not put it back to 5 minutes.
- Turning the tablet rotates the screen, and `iio-sensor-proxy` is running after a fresh install without a hand-typed `udevadm trigger`.
- Sound, the power applet, and System Settings → Screen Locking open.
- With Nomad running, shutdown or reboot finishes without waiting on leftover container processes. After the next boot, Nomad, Open WebUI, and the Nomad Ollama are running again.

### Asus Vivobook S16 (laptop)

- Live USB and an installed boot reach Plasma on Wayland.
- Keyboard, trackpad, and Wi-Fi work for the install.
- The lock screen does not show fingerprint or smartcard hints.
- `apt update` sees the Cyberdeck repository, and a Cyberdeck package is preferred over a Debian package of the same name.

### Desktop with an NVIDIA RTX 3060 Ti, HDMI

- Live and installed sessions show a picture on the HDMI port.
- Plasma reaches a desktop. Do not assume which NVIDIA driver branch that is until this ISO is the one on the machine.
- Shutdown returns to firmware.

This document is licensed under [CC BY 4.0](../LICENSE-docs).
