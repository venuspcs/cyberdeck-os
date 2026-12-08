# Cyberdeck OS

Cyberdeck OS is a lean, open-source Linux distribution for cyberdecks. It is built by the Cyberdeck OS maintainers for anyone who wants a deck that can carry an offline library.

The system is a Debian 13 live and installable OS. Its job is to run Project Nomad, an offline knowledge server made of Docker apps (Kiwix, Jellyfin, Open WebUI with Ollama, Meshtastic Web, and the rest of the Nomad set), and nothing extra. Anything beyond the baseline in the spec is installed from the terminal, from Nomad, or from Flatpak. Welcome can also install ROCm or CUDA when that hardware is present. Those two stacks are not part of the image. The OS is free to use.

A plain-language overview of the project, the public downloads, tested hardware, and what comes next is in [docs/OVERVIEW.md](docs/OVERVIEW.md).

**Status: Cyberdeck OS 1.0 is out.** [Version 1.0](https://github.com/venuspcs/cyberdeck-os/releases/tag/v1.0.0) (`v1.0.0`, 8 December 2026) is the latest download, a Full and a Lite image for AMD64. [Release Candidate 1.2 (Homestead)](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.7.0-rc1.2) (`v0.7.0-rc1.2`) stays available as the previous release candidate. [Beta 3.2, v0.6.2-beta3.2](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.2-beta3.2), [Beta 3 (Scythe), v0.6.0-beta3](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.0-beta3), Beta 1 (Plow) and Alpha 3 (Hatchet) stay up as earlier images.

## Version 1.0

[Version 1.0](https://github.com/venuspcs/cyberdeck-os/releases/tag/v1.0.0) was published 8 December 2026. It has no codename. Full is about 7.8 GB joined, in four parts (`Cyberdeck-OS-1.0-full.iso.part-aa` through `part-ad`). Lite is about 2.7 GB joined, in two parts (`part-aa` and `part-ab`). The release page also has `SHA256SUMS`. Both ISOs were built on the maintainer's machine. Full is installed and running on the maintainer's desktop (RTX 3060 Ti); other hardware is untested.

The Lite ISO adds `pulseaudio-utils` and `libcanberra-pulse` so AIME's voice and the KDE sound test work. Full does not have them yet; on Full run `sudo apt install pulseaudio-utils libcanberra-pulse` if AIME's voice is silent.

### Release Candidate 1.2 (Homestead), previous release candidate

[Release Candidate 1.2](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.7.0-rc1.2) is the previous release candidate, published 6 December 2026. Full is about 7.2 GB joined, in four parts (`part-aa` through `part-ad`). Lite is about 2.1 GB joined, in two parts (`part-aa` and `part-ab`). The release page also has `SHA256SUMS` and the RC1.1 to RC1.2 in-place upgrade script. CI built both images and booted them in QEMU (BIOS, UEFI, and Secure Boot). The fixes in the release notes were applied by hand on two real machines; the packaged ISOs were smoke-tested in a VM.

## Beta 3.2

[Beta 3.2](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.2-beta3.2) is published as a pre-release with a Full and a Lite ISO. It is the bug-fix and installer-options release on top of Beta 3.1. The changes are listed in [CHANGELOG.md](CHANGELOG.md) and [docs/releases/beta3.2.md](docs/releases/beta3.2.md). It has been built and checked in CI only, including an NVIDIA 7.x kernel CI job that does not change the ISO. Do not treat boot, the installer, Secure Boot, graphics (including NVIDIA and the nouveau entry), touch, sound, or the new installer pages as confirmed on real hardware. Hardware test reports are welcome on [GitHub issues](https://github.com/venuspcs/cyberdeck-os/issues). The hardware checklist is in [docs/BETA3.2.md](docs/BETA3.2.md).

## Beta 3.1

[Beta 3.1](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.1-beta3.1) is published as a pre-release with a Full and a Lite ISO. It has been tested in QEMU only. Do not treat boot, touch, graphics, sound, rotation, or shutdown as confirmed on real hardware. Hardware test reports are welcome on [GitHub issues](https://github.com/venuspcs/cyberdeck-os/issues). The image summary and checklist are in [docs/BETA3.1.md](docs/BETA3.1.md).

AIME is a separate app. The current public release is [1.2.0](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v1.2.0). Security hardening release: fixes 5 privately reported security issues in the local API, approval dialog, agent sandbox, voice/JARVIS inputs and peer link. Thanks to Nathan (nathan-v) for responsible disclosure. Details will follow in security advisories. All users should update. At the time of Beta 3.1, the public AIME release was 1.0.8.

What changed from Beta 3:

- Nomad, Open WebUI, and Ollama come back after a reboot. Shutdown waits long enough for Docker to stop those containers properly.
- Faster login. A lock-screen hardware check no longer holds up the login screen at boot.
- Better tablet and touch support: auto-rotate on a touch tablet with a tilt sensor, Maliit as the on-screen keyboard on the desktop, and an on-screen keyboard on the login screen. Button and tablet tools are included (input-remapper, piper, solaar, and KDE drawing tablet support).
- Maker tools: Arduino IDE 2.3.11, arduino-cli, PlatformIO, qFlipper, ufbt, esptool, avrdude, and serial terminals (tio and gtkterm).
- A memtest86+ entry on the boot menu, and lm-sensors for hardware temperature readings.
- A signed Cyberdeck apt repository keyring, so new installs can get Cyberdeck package updates from the official repo.
- In the installer Extras step, Artex is marked testing only, and Project Nomad is optional.
- Optional new wallpapers and boot art. The current Daybreak, Nightwatch, and login defaults stay the same unless you pick the extras.
- A fix for duplicate Conky widgets after login.

## Beta 3 (Scythe)

[Beta 3 (Scythe)](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.0-beta3) stays published as the previous stable beta, with a Full and a Lite ISO. The Beta 3.1 list is in [docs/BETA3.1-ISSUES.txt](docs/BETA3.1-ISSUES.txt).

Hardware results from 2 December 2026 (America/Chicago), on test images, not on a published `v0.6.0-beta3` ISO:

- **Getac F110 G5** (UEFI, NVMe, capacitive touchscreen): a first Calamares install failed at the bootloader step (the installer tried to run a command named `True`, because `grubInstall` was a boolean). After the live-session `bootloader.conf` was corrected, a fresh graphical install completed and the installed system booted. That configuration is in the published v0.6.0-beta3 ISO. This page does not call a published ISO hardware-verified until that exact image is installed on this tablet.
- **In-place upgrades from Beta 2** (no wipe) booted on an Asus Vivobook S16 and on an AMD64 desktop with an RTX 3060 Ti. The desktop is running Plasma Wayland on kernel 6.12 with the NVIDIA 550 driver. Those upgrades used a maintainer script, not a package on GitHub Releases. There is no public in-place upgrade to download. A fresh install from the official ISO is the documented path for a new disk.

Still unconfirmed on hardware: display scaling and refresh at 1440p and 4K, an encrypted (LUKS) install on a real NVMe drive, and Meshtastic with a radio attached.

What is in the branch, including items that shipped in Beta 3.1:

- **Apt updates without reflashing.** Cyberdeck OS packages ship from a signed apt repository at `https://venuspcs.github.io/cyberdeck-os/apt` (suite `trixie`). A Beta 3.1 install includes the `cyberdeck-archive-keyring` package, which owns the source file and a pin so Cyberdeck packages win over Debian. Do not script a second `cyberdeck.sources`. An existing machine adds the repository with [docs/apt-repo.md](docs/apt-repo.md). `scripts/apt-repo.sh` builds the repository. Publishing a new package still needs the signing key, which is not in this tree.
- **Debian branding.** The branch replaces Debian logos, the Plasma theme, Plymouth, and the login banner with Cyberdeck OS. A source check fails when those user-visible Debian marks remain.
- **NVIDIA.** Module options turn `nvidia-drm` modeset and fbdev on. Plasma Wayland is the automatic session when the installed driver major version is 565 or newer. An in-place updater is in `packages/nvidia-update`. Open 595 modules are in the test-image notes, and this page has no hardware result for 595. The Beta 2 desktop row below is separate: that machine booted Plasma Wayland on kernel 6.12 with NVIDIA 550. Automatic Wayland selection in this branch starts at driver major 565.
- **Conky** reads the battery and network adapters that are actually present. It does not assume `BAT0` and `wlan0`.
- **Project Nomad.** `/var/lib/cyberdeck/nomad.done` stops first-run setup from starting again. The branch adds a Project Nomad menu entry and a desktop icon after setup has finished.
- **Nomad fixes in the tree.** Setup reuses an Ollama that is already listening on port 11434. `meshtasticd` retries until the CH341 USB radio (`1a86:5512`) enumerates. A NetworkManager hook refreshes container networking after a link or DHCP change. Supply Depot has an Install All Updates action.
- **Secure Boot module signing.** `cyberdeck-secureboot-sign` (menu name: Set up VirtualBox for Secure Boot) signs VirtualBox and NVIDIA DKMS modules with a machine-local Machine Owner Key. The next reboot still enrolls that key on the blue MokManager screen.
- **Artex (optional).** Install Extras lists it under Security. It is not part of the base image. It binds to loopback and refuses any model URL that is not local Ollama on port 11434. The installer prints: "For Testing Purposes Only - use only on your own hardware and network".

**Version 1.0** is the latest download, [v1.0.0](https://github.com/venuspcs/cyberdeck-os/releases/tag/v1.0.0). [Release Candidate 1.2 (Homestead)](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.7.0-rc1.2) stays available as the previous release candidate. Earlier images: [Beta 3.2](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.2-beta3.2), [Beta 3 (Scythe)](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.0-beta3), [Beta 1 (Plow)](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.4.0-beta1) and [Alpha 3 (Hatchet)](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.3.0-alpha3).

## Install

Download the parts for the image you want from [Version 1.0](https://github.com/venuspcs/cyberdeck-os/releases/tag/v1.0.0): `Cyberdeck-OS-1.0-lite.iso.part-aa` and `part-ab` (about 2.7 GB joined) or `Cyberdeck-OS-1.0-full.iso.part-aa` to `part-ad` (about 7.8 GB joined), plus `SHA256SUMS`.

Linux, in the folder that contains the parts (Lite shown; use `full` for the other image):

```sh
cat Cyberdeck-OS-1.0-lite.iso.part-* > Cyberdeck-OS-1.0-lite.iso
sha256sum -c --ignore-missing SHA256SUMS
```

`--ignore-missing` is there because `SHA256SUMS` lists both images. Every line should say `OK`. Do not write a USB if a line says `FAILED`.

Windows PowerShell, in that same folder. Lite is two parts. For Full, join `part-aa` through `part-ad` the same way.

```powershell
cmd /c copy /b Cyberdeck-OS-1.0-lite.iso.part-aa+Cyberdeck-OS-1.0-lite.iso.part-ab Cyberdeck-OS-1.0-lite.iso
Get-FileHash -Algorithm SHA256 .\Cyberdeck-OS-1.0-lite.iso
Get-Content .\SHA256SUMS
```

PowerShell prints the hash in uppercase. `SHA256SUMS` uses lowercase. They are the same value. The Lite ISO hash is `a25b022d92dd502048276f1450da048e74bbb948b1a5a979a22819ae14e7390f`. The Full ISO hash is `f7d9accd8b8d9cfa2d3764729ebe24ba18a61fbcb2bb85e698438beefddf06c0`.

1. Write the joined ISO to a USB. Use 16 GB or larger for Full, and 4 GB or larger for Lite. This erases the USB. Use balenaEtcher, Rufus in DD Image mode, or `dd`. If the stick is already a Ventoy disk, copy the ISO onto it.
2. Boot the USB in UEFI or legacy BIOS. Secure Boot can stay on. On the ASUS Vivobook S16, if the USB will not start, temporarily turn off the other boot entries or use the F8/Esc menu. On that test machine those entries come back after install.
3. The live desktop signs in by itself as `cyberdeck`. Open **Install Cyberdeck OS**. Back up your files first.
4. After the first login, Project Nomad Setup asks before it downloads anything. Nomad on this computer is http://127.0.0.1:8080 with no password. From another computer on the LAN, use https://&lt;this-computer&gt;:8443 for Nomad and port 3443 for Open WebUI, and sign in with the account you created.

Checksum commands, firmware notes, and fixes are in [docs/INSTALL.md](docs/INSTALL.md).

The full locked spec is in [docs/SPEC.md](docs/SPEC.md). The milestone checklist is in [docs/ROADMAP.md](docs/ROADMAP.md).

## Beta 2 (Harrow)

Beta 2 has no public ISO and no `v0.5.0-beta2` tag. It was rolled out as an in-place upgrade on the maintainer's test machines, and both booted to KDE Plasma on Wayland:

- Asus Vivobook S16 cyberdeck, Ryzen AI 9 HX 370. Wi-Fi (MT7922) stayed up on WPA2 after the powersave fix. Wayland works.
- AMD64 desktop with an RTX 3060 Ti. Wayland works on kernel 6.12 with NVIDIA 550.

## What the Beta 1 ISO contains

[Beta 1 (Plow)](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.4.0-beta1) is build 3. It boots with Secure Boot left on and the factory Microsoft keys. The USB and the installed system start from Debian's Microsoft-signed shim, then Debian's signed GRUB, then the signed kernel.

That image also has automatic multi-WAN load balancing (Ethernet, Wi-Fi, and a USB tether share new connections; `cyberdeck-multiwan status`), Meshtastic web on https://localhost:9443, power profiles (plugged in Performance, battery Balanced, low battery Power Saver), the Ocean sound theme, a readable GRUB menu, and a corrected live splash. The live desktop has the manual, one Install Cyberdeck OS icon, and AIME - Offline AI Agent. The installed desktop has the manual, Install Extras, Project Nomad Setup, Open WebUI, and AIME - Offline AI Agent, and no installer icon. AIME itself is not installed. The shortcut opens the download page.

Nomad on this computer stays open at http://127.0.0.1:8080. From another computer on the local network it is https://&lt;this-computer&gt;:8443, and Open WebUI is https://127.0.0.1:3443 here and on port 3443 from the LAN. Both remote pages use your Cyberdeck login. The install account is not in the `docker` group. The NVIDIA 550 driver is not in this image.

## AIME

AIME is the offline AI agent. It ships from this repository on its own `aime-v*` releases, separate from the OS ISO. The latest published release is [AIME 1.2.0](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v1.2.0) (`aime-v1.2.0`). Security hardening release: fixes 5 privately reported security issues in the local API, approval dialog, agent sandbox, voice/JARVIS inputs and peer link. Thanks to Nathan (nathan-v) for responsible disclosure. Details will follow in security advisories. All users should update. The file is `AIME-aime-v1.2.0-x86_64.flatpak`. Its checksum is in that release's SHA256SUMS. It is a Flatpak. It uses Ollama on the same computer, and it does not run as root. The desktop shortcut on Cyberdeck OS opens that download page. AIME is not installed by the ISO.

The Beta 3 full-image work can bundle a Flatpak built from the `aime-1.0.6` branch. That version has no published `aime-v*` tag.

## Features

- Debian 13 base with a newer backported kernel, so newer hardware (including the AMD XDNA NPU on Ryzen AI HX370) can work.
- AMD64 and ARM64 only. One generic ARM64 UEFI image for laptops, desktops, and boards, plus separate images for phones, tablets, and the Raspberry Pi 5.
- KDE Plasma on Wayland. Plasma Mobile on phones and tablets.
- Live boot from USB, SD, or similar media into the full desktop, with Nomad usable in that session.
- An **Install Cyberdeck OS** desktop icon that launches Calamares, with erase-disk, install-alongside, and manual partitioning. Full-disk encryption is optional.
- Erase-disk installs use GPT, including drives larger than 2 TB, with one Btrfs root after the EFI system partition. Install alongside keeps the other operating system and adds a Btrfs root in the free space. Snapshots run before every update, with rollback from the boot menu (Snapper and grub-btrfs style).
- A first-boot Welcome app: choose Daybreak or Nightwatch, pick the `/library` drive, join Wi-Fi, install ROCm or CUDA when the hardware needs it, set a password, then install Project Nomad and its containers.
- Nomad admin stays on port 8080 on this computer, with no password. From another computer on the LAN it is https://&lt;this-computer&gt;:8443, and the login is a Cyberdeck administrator account. Open WebUI is https://&lt;this-computer&gt;:3443 with that same login, here and on the LAN. Ollama stays on localhost port 11434.
- Firefox ESR, Google Chrome (from Google's apt repository, installed when online), full media codecs, VLC, a Jellyfin client, LibreOffice, Flatpak with Flathub, firmware, Mesa/Vulkan, Meshtastic tools, and a ham/SDR set (GQRX, WSJT-X, Fldigi, CHIRP).
- A host firewall enabled by default.
- Automatic multi-WAN load balancing. When Ethernet, Wi-Fi, and a USB tether are up together, new connections are spread across the healthy links and a dead link is dropped. This is per-flow routing, not single-stream bonding. The kernel hashes each connection, including its ports. One download stays on one link. `cyberdeck-multiwan status` shows the choice. Set `ENABLED=no` in `/etc/cyberdeck/multiwan.conf` to turn it off.
- In-kernel AMD and Intel NPU support. Beta 2 (Harrow) installs the NVIDIA 550 driver and builds it for the Debian 13 6.12 kernel. An NVIDIA GPU uses that kernel and Plasma on X11. ROCm and CUDA are offered from Welcome when that hardware is present, and they are not part of the image.
- An offline package cache on `/library`, a Cyberdeck Control Panel, and a low-power/solar mode toggle.
- Two themes, with working names Daybreak (light) and Nightwatch (dark). Each has its own rural homestead / off-grid wallpaper. Boot splash and login follow the selected theme. The theme can switch automatically at sunrise and sunset, by location or by set times.
- A red night-vision mode (red-only screen filter) and a high-contrast sunlight mode for outdoor screens.
- A Field Dashboard on the desktop, built as a KDE Plasma widget. Tiles can be added, removed, rearranged, and resized, with settings per tile: internal battery, multiple Bluetooth batteries, multiple Bluetooth solar charge controllers, drive space, Nomad status, Meshtastic node count, and GPS time. New BLE batteries and controllers are added as drivers.
- Offline OpenStreetMap maps, with tiles stored on `/library`.
- Custom boot splash, wallpaper, and logo. Daybreak and Nightwatch wallpapers are in the tree.
- Release codenames taken from homestead tools for the Alpha, Beta and Release Candidate builds. Version 1.0 has no codename.
- A How-To under [docs/guide/](docs/guide/README.md), written for the Beta 1 image, and an offline manual shipped with that image. PDF, Kiwix ZIM, and ODT exports of the full guide are still the spec's offline set.

## System requirements

These figures are estimates. RC1 testing will confirm them.

**Bare minimum to boot and install:** a machine sold as 4 GB of RAM and 64 GB of disk. That is basic use only. Turn off Ask Cyberdeck AI, Android, and modern games. The installer counts gibibytes and stops a little under those labels, so that machine still passes. A 32 GB disk or 2 GB of RAM does not.

**AMD64 boot:** the Lite and Full ISOs are hybrid images meant to start on x86-64 PCs from about 2009 through current machines, from USB or a disc, in legacy BIOS or UEFI, including Secure Boot and 32-bit UEFI. That rule does not apply to ARM64 or Raspberry Pi images.

**Minimum (all features work, a bit slower):** a 64-bit 4-core Intel or AMD CPU from about 2015 or newer; 8 GB RAM; a 128 GB SSD, not counting the offline library; a Vulkan-capable GPU (Intel HD 500 or newer, AMD GCN or newer, NVIDIA GTX 900 or newer); UEFI firmware.

**Recommended (smooth with Ask Cyberdeck AI, gaming, and Android):** a 6- to 8-core Ryzen 5000 or Intel 11th gen or newer; 16 GB RAM (the offline AI wants about 4–6 GB free); a 256 GB NVMe SSD; recent AMD or Intel graphics, or an NVIDIA RTX; TPM 2.0 and Secure Boot. The public image's disk encryption is a passphrase. TPM unlock is later.

**Offline library (Project Nomad):** a separate drive of 1 TB or larger. 4 TB is a comfortable size.

ARM64 and Raspberry Pi (Pi 4 and Pi 5) support is on hold, planned for RC1. Other ARM boards (Orange Pi, Rock Pi, and the like) through Armbian are planned for version 1.0. x86 single-board computers such as the LattePanda use this AMD64 ISO.

## Supported hardware

Apple Silicon is outside this project.

| Hardware | Architecture | Session | Image | Status |
| --- | --- | --- | --- | --- |
| PCs and laptops | AMD64 | KDE Plasma (Wayland) | Live and installer ISO (Full and Lite) | Version 1.0, [v1.0.0](https://github.com/venuspcs/cyberdeck-os/releases/tag/v1.0.0). Previous release candidate: Release Candidate 1.2 (Homestead), [v0.7.0-rc1.2](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.7.0-rc1.2). Earlier pre-releases: Beta 3.2, [v0.6.2-beta3.2](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.2-beta3.2), and Beta 3 (Scythe), [v0.6.0-beta3](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.0-beta3) |
| Generic UEFI laptops, desktops, and boards | ARM64 | KDE Plasma (Wayland) | One generic UEFI image | On hold |
| PinePhone Pro | ARM64 | Plasma Mobile | Per-device image | On hold |
| Librem 5 | ARM64 | Plasma Mobile | Per-device image | On hold |
| PineTab2 | ARM64 | Plasma Mobile | Per-device image | On hold |
| Raspberry Pi 5 | ARM64 | KDE Plasma (Wayland) | Per-device image | On hold |

Phone and tablet images are on hold. The current work is the AMD64 image. Per-device notes live under [devices/](devices/README.md).

## Tested on (hardware)

Reports use the columns in [docs/HARDWARE.md](docs/HARDWARE.md). Add a row by opening a [Hardware test report](https://github.com/venuspcs/cyberdeck-os/issues/new?template=hardware_test_report.md).

| Device | CPU/GPU | Build/version | Live boot | Install | Wi-Fi | Audio | Notes | Tester |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Getac F110 G5 | Intel-based rugged tablet, capacitive touchscreen, UEFI, NVMe | Beta 3 (Scythe), fresh Calamares install, 2 December 2026. At the time of that test, the public ISO had not been posted yet. Test image after a live-session bootloader.conf correction | Not separately reported | Fresh install completed and the installed system booted | Not reported | Not reported | First attempt failed at the Calamares bootloader step (`grubInstall: true` ran as the command `True`). After that configuration was corrected in the live session, the install booted. The published v0.6.0-beta3 ISO includes that fix; this exact published image has not been retested on this tablet | Project maintainer |
| Asus Vivobook S16 (M5606WA) | AMD Ryzen AI 9 HX 370, Radeon 890M, MT7922 | Beta 3 (Scythe), in-place upgrade from Beta 2, 2 December 2026. No public ISO for that upgrade | Not part of this report | Upgrade booted | Not reported | Not reported | Maintainer in-place upgrade, no wipe. Not a GitHub Release package | Project maintainer |
| AMD64 desktop | RTX 3060 Ti | Beta 3 (Scythe), in-place upgrade from Beta 2, 2 December 2026. No public ISO for that upgrade | Not part of this report | Upgrade booted | Not reported | Not reported | Maintainer in-place upgrade, no wipe. Plasma Wayland on kernel 6.12 with NVIDIA 550. Open 595 is in the test branch; there is no hardware result for 595 | Project maintainer |
| Asus Vivobook S16 (M5606WA) | AMD Ryzen AI 9 HX 370, Radeon 890M, MT7922 | Beta 2 (Harrow), in-place upgrade, no public ISO | Not part of this report | Upgrade booted | Stable on WPA2 after the powersave fix | Not reported | Plasma Wayland works | Maintainer |
| AMD64 desktop | RTX 3060 Ti | Beta 2 (Harrow), in-place upgrade, no public ISO | Not part of this report | Upgrade booted | Not reported | Not reported | Plasma Wayland works on kernel 6.12 with NVIDIA 550 | Maintainer |
| Asus Vivobook S16 (M5606WA) | AMD Ryzen AI 9 HX 370, Radeon 890M, MT7922 | History: Build 2 | Works | Works | Stable | Not reported | Installs and boots, feels fast, Wi-Fi and Ethernet stayed up, no Debian branding. Chrome, Discover, both kernels, and ufw were OK | Maintainer |
| Asus Vivobook S16 (M5606WA) | AMD Ryzen AI 9 HX370, Radeon 890M | History: Cyberdeck OS Version 1 (Alpha), pre-fix ISO | Works | Works | Starlink 5 GHz fails | Unknown | MT7922 (`mt7921e`) on kernel `7.3.4+deb13` dropped every few minutes, then failed immediately at 802.11 authenticate on a Starlink Mini SSID (5 GHz, Ethernet plugged into that router, `CONN_FAILED`). Another SSID worked. The same laptop worked on Zorin OS and Linux Mint. The image after this report keeps MediaTek firmware on Debian 13, disables scan MAC randomization, uses a stable connection MAC, leaves powersave off, and lists the Debian 13 6.12 kernel on the GRUB menu. Branding, wallpaper, manual, and Nomad autorun issues were also found on the pre-fix ISO | Maintainer |
| QEMU (BIOS and UEFI) | Virtual machine, no GPU | Local full ISO `4d1a64bf8b7652401d24b3a4f1f87afd1f0fa4c85d10ecd91a86fe54462ecdc4` | Works, BIOS and UEFI, Plasma Wayland | Erase install boots to SDDM under UEFI. Snapper snapshots appear in the GRUB menu after an update | n/a | n/a | Calamares opened after the launcher fix was applied in the live session. Install alongside kept an existing ext4 file, then GRUB stopped at a prompt | Project QEMU test |

## Roadmap

1. **Alpha 3 (Hatchet)** is published: [v0.3.0-alpha3](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.3.0-alpha3).
2. **Beta 1 (Plow)** is published, an earlier image: [v0.4.0-beta1](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.4.0-beta1).
3. **Beta 2 (Harrow)** was an in-place test upgrade. It has no public ISO.
4. **Beta 3 (Scythe)** is published as the previous stable beta [v0.6.0-beta3](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.0-beta3) (3 December 2026). It has booted on real hardware (see the table above).
5. **Beta 3.1** is published as the pre-release [v0.6.1-beta3.1](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.1-beta3.1) (5 December 2026). It has been tested in virtual machines only and is untested on real hardware.
6. **Beta 3.2** is published as the previous pre-release [v0.6.2-beta3.2](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.2-beta3.2) (5 December 2026). It has been built and checked in CI only and is untested on real hardware.
7. **Release Candidate 1.2 (Homestead)** is the previous release candidate, [v0.7.0-rc1.2](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.7.0-rc1.2) (6 December 2026).
8. **Version 1.0** is published, [v1.0.0](https://github.com/venuspcs/cyberdeck-os/releases/tag/v1.0.0) (8 December 2026). It has no codename.
9. After that, [docs/ROADMAP.md](docs/ROADMAP.md) still calls for a generic ARM64 UEFI image (on hold), then the first phone or tablet image (PinePhone Pro, Librem 5, or PineTab2), then the other two handhelds and the Raspberry Pi 5.

Finished images are published on GitHub Releases with SHA256 checksums. Files larger than 2 GB are split, and the plan is still to mirror those on SourceForge. Numbered releases take a homestead-tool codename.

## Build the AMD64 image

The first image is an AMD64 hybrid ISO built with Debian live-build.

```sh
sudo scripts/build-amd64.sh ci
```

`full` is the image GitHub Actions builds. A live session of that profile was opened under QEMU and the Calamares partition page was screenshotted after the launcher fix was applied in the session. The ISO artifact from the run before that fix does not include it. `sudo scripts/build-amd64.sh ci` is the smaller profile used while bringing the build up. Details and the limits of that test are in [build/amd64/README.md](build/amd64/README.md).

## Repository layout

| Path | What it holds |
| --- | --- |
| [build/](build/README.md) | live-build configuration, split by architecture |
| [installer/](installer/README.md) | Calamares configuration |
| [firstboot/](firstboot/README.md) | Welcome app, Nomad install, and `/library` drive setup |
| [dashboard/](dashboard/README.md) | Field Dashboard Plasma widget and device drivers |
| [packages/](packages/README.md) | Package lists for the image |
| [devices/](devices/README.md) | Per-device ARM images |
| [control-panel/](control-panel/README.md) | Cyberdeck Control Panel |
| [branding/](branding/README.md) | Daybreak and Nightwatch art, boot splash, login, and logo |
| [scripts/](scripts/README.md) | Maintainer scripts |
| [docs/](docs/README.md) | Spec, roadmap, and the How-To guide |

## Contributing

Hardware reports and the How-To are the most useful contributions right now.

Read [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md). Security reports go through [SECURITY.md](SECURITY.md).

Issue templates:

- [Bug report](.github/ISSUE_TEMPLATE/bug_report.md)
- [Hardware report](.github/ISSUE_TEMPLATE/hardware_report.md)
- [Hardware test report form](.github/ISSUE_TEMPLATE/hardware_report.yml)
- [Feature request](.github/ISSUE_TEMPLATE/feature_request.md)

## License

- Code, build configuration, and scripts: GNU General Public License v3. See [LICENSE](LICENSE).
- Project documentation, including this README, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, the Markdown under `.github/`, and [docs/](docs/README.md): Creative Commons Attribution 4.0 International. See [LICENSE-docs](LICENSE-docs).

