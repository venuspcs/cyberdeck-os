# Cyberdeck OS overview

Last updated: Dec 8, 2026 (America/Chicago).

This page is a plain-language tour of the operating system: what it is, what you can download, which machines have been tried, and what comes next. The locked requirements stay in [SPEC.md](SPEC.md). The milestone checklist stays in [ROADMAP.md](ROADMAP.md).

AIME, the offline AI agent, has its own release track. Versions, install notes, and AIME's plans are in [packages/aime/OVERVIEW.md](../packages/aime/OVERVIEW.md). Tags that start with `aime-v` are not listed in the table below.

## What Cyberdeck OS is

Cyberdeck OS is a free, open-source Linux system for cyberdecks, homestead computers, and anyone who wants a machine that can carry an offline library. It is a Debian 13 live system you can also install. Its job is to run Project Nomad, a set of apps on this computer (Kiwix, Jellyfin, Open WebUI with Ollama, Meshtastic Web, and the rest of the Nomad set), without turning the disk into a general-purpose download pile.

**Status: Cyberdeck OS 1.0 is out.** The latest download is **[Version 1.0](https://github.com/venuspcs/cyberdeck-os/releases/tag/v1.0.0)**, `v1.0.0` (8 December 2026), on the [releases page](https://github.com/venuspcs/cyberdeck-os/releases). It is two AMD64 images, Full (about 7.8 GB, four parts) and Lite (about 2.7 GB, two parts). Both ISOs were built on the maintainer's machine. Full is installed and running on the maintainer's desktop (RTX 3060 Ti); other hardware is untested. Join the parts, check `SHA256SUMS` with `--ignore-missing`, then write a USB. The step-by-step is [INSTALL.md](INSTALL.md). Use a USB of 16 GB or larger for Full and 4 GB or larger for Lite. Writing the stick erases it. [Release Candidate 1.2 (Homestead)](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.7.0-rc1.2) stays available as the previous release candidate.

## Key features

These are things the repository and the public images actually describe. A few items in the spec (the Field Dashboard and the Cyberdeck Control Panel) are reserved directories with no application in the tree yet. They are not listed here as if they already run.

- **Offline library.** Project Nomad is the offline knowledge server. On a new install it asks before it downloads anything. On this computer, Nomad admin is http://127.0.0.1:8080 with no password. From another computer on the same local network it is https://&lt;this-computer&gt;:8443, and Open WebUI is on port 3443. Those remote pages use your Cyberdeck login. Ollama stays on this computer, port 11434. The public internet cannot reach those ports.
- **Full and Lite.** Version 1.0 ships both. Full is the larger desktop. Lite is the smaller download; its Install Extras offers everything Full has. Both use the Calamares installer and can boot UEFI or legacy BIOS.
- **Desktop.** KDE Plasma. Daybreak (light) and Nightwatch (dark) are the two themes, with homestead wallpapers. The live session signs in by itself as `cyberdeck`. The live desktop has **Install Cyberdeck OS**. The installed desktop does not keep the installer icon. A How-To written for Beta 3 ships on the desktop as a PDF and an ODT file. The chapters are under [guide/](guide/README.md).
- **Secure Boot.** Beta 1 and Beta 3 can boot with Secure Boot left on and the factory Microsoft keys. The USB starts from Debian's signed shim, then Debian's signed GRUB, then the signed kernel. Alpha 3 (Hatchet) is the exception: its release notes say to turn Secure Boot off before you boot that older USB. Optional disk encryption is a passphrase you choose. It is off unless you turn it on.
- **Mesh radio.** `meshtasticd` serves Meshtastic Web at https://localhost:9443. The browser warns once about the certificate it creates. The TCP API is on port 4403. Both stay on this computer and the local network. A radio attached to a real machine is still unconfirmed. MeshCore Web is not installed.
- **More than one internet link.** When Ethernet, Wi-Fi, and a USB tether are up together, new connections spread across the healthy links. One download stays on one link. `cyberdeck-multiwan status` shows the choice. Turn it off with `ENABLED=no` in `/etc/cyberdeck/multiwan.conf`.
- **AIME.** The offline AI agent is a separate Flatpak, published as its own `aime-v*` releases. The current public tag is [`aime-v1.2.0`](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v1.2.0). Security hardening release: fixes 5 privately reported security issues in the local API, approval dialog, agent sandbox, voice/JARVIS inputs and peer link. Thanks to Nathan (nathan-v) for responsible disclosure. Details will follow in security advisories. All users should update. The checksum is in that release's SHA256SUMS. On Cyberdeck OS the desktop shortcut **AIME - Offline AI Agent** opens that download page. AIME is not installed by the ISO. Details are on the [AIME overview](../packages/aime/OVERVIEW.md).
- **Ham and SDR tools on the full image.** The Beta 3 How-To lists GQRX, WSJT-X, Fldigi, CHIRP, JS8Call, Pat, Dire Wolf, Xastir, and gpsd. FoxtrotGPS is not in Debian 13, so it is not installed.
- **Install Extras.** Extra programs (including Arduino IDE and PlatformIO) download when you are online and you agree. They are not stored inside the ISO. Beta 3's Install Extras is a catalog you pick from. Artex, under Security, is testing-only. It binds to this computer and refuses any model URL that is not local Ollama. The installer prints: "For Testing Purposes Only - use only on your own hardware and network".
- **Firewall.** Incoming traffic is dropped. Outgoing traffic is allowed. The install account is not in the `docker` group, so administrator tools ask for your password.

Welcome can also offer ROCm or CUDA when that hardware is present. Those two stacks are not part of the image.

NVIDIA notes differ by image, so they are not one feature line. Beta 1 does not include the NVIDIA 550 driver. Beta 2 and the Beta 3 test notes talk about an open 595 driver and Plasma on Wayland when the driver major version is 565 or newer. The hardware that was actually tried stayed on kernel 6.12 with the NVIDIA 550 driver. There is no hardware result for 595.

## Public releases

These are the Cyberdeck OS images. Dates are the GitHub publish dates. AIME tags are left out on purpose. The current AIME download is [`aime-v1.2.0`](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v1.2.0). See the [AIME overview](../packages/aime/OVERVIEW.md).

Release names for the Alpha, Beta and Release Candidate builds come from homestead tools. Version 1.0 has no codename.

**Version 1.0** was published 8 December 2026: [Version 1.0](https://github.com/venuspcs/cyberdeck-os/releases/tag/v1.0.0).

| Release | Released | What changed |
| --- | --- | --- |
| [Alpha 3 (Hatchet)](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.3.0-alpha3), `v0.3.0-alpha3` | Nov 27, 2026 | First public AMD64 pre-release in this set (build id 3). A Debian 13 live and install image that identifies itself as Cyberdeck OS Alpha 3 (Hatchet), with Project Nomad, Daybreak and Nightwatch, and a split ISO. Secure Boot is off for this image. The release asks for testers with an NVIDIA GPU, Intel graphics, or an older PC. A maintainer's Asus Vivobook S16 ran build 2. |
| [Beta 1 (Plow)](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.4.0-beta1), `v0.4.0-beta1` | Nov 28, 2026 | Public AMD64 pre-release, build 3. Secure Boot can stay on. Adds multi-WAN load balancing, Meshtastic Web, power profiles (Performance, Balanced, Power Saver), the Ocean sound theme, and a readable GRUB menu. Remote Nomad and Open WebUI ask for your login. The NVIDIA 550 driver is not in this image. A maintainer tested it on an Asus Vivobook S16 (Ryzen AI 9 HX 370): live USB, install, installed boot, and the Nomad first-boot install all completed. The joined ISO is about 4.5 GB, in three parts. |
| Beta 2 (Harrow) | Not published | No public ISO and no `v0.5.0-beta2` tag. It was an in-place upgrade on the maintainer's test machines, not a file on the releases page. An Asus Vivobook S16 (Ryzen AI 9 HX 370) and an AMD64 desktop with an RTX 3060 Ti both booted KDE Plasma on Wayland. Wi-Fi on the Vivobook stayed up on WPA2 after a powersave fix. The desktop used kernel 6.12 and the NVIDIA 550 driver. The image notes include an open NVIDIA 595 driver that has not been tested on hardware. Notes: [BETA2.md](BETA2.md). |
| [Beta 3 (Scythe)](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.0-beta3), `v0.6.0-beta3` | Dec 3, 2026 | Previous stable beta. Two images: Full (about 7.4 GB, four parts) and Lite (about 1.7 GB, one file). Full can bundle AIME 1.0.6, which has no `aime-v*` tag. Lite is the repair image and opens the AIME download page. Since Beta 1: a Lite image, an Install Extras catalog, Nomad no longer starting its installer at first login, installer fixes (including the Calamares bootloader step on UEFI), multi-WAN, and container networking restored after Wi-Fi or DHCP changes. MeshCore Web and the signed apt repository are not in this release. Join steps: [docs/releases/beta3.md](releases/beta3.md). |
| [Beta 3.1](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.1-beta3.1), `v0.6.1-beta3.1` | Dec 5, 2026 | Previous pre-release. Tested in virtual machines only; untested on real hardware. Two images: Full (about 7.2 GB, four parts) and Lite (about 1.8 GB, one part, because Lite is under 1900M). Adds a Nomad reboot fix, faster login, tablet and touch tools (auto-rotate, Maliit, login-screen keyboard), maker tools (Arduino IDE 2, PlatformIO, qFlipper, and related tools), memtest86+, lm-sensors, a signed apt keyring, optional wallpapers and boot art, and a duplicate-Conky fix. Join steps: [docs/releases/beta3.1.md](releases/beta3.1.md). |
| [Release Candidate 1.2 (Homestead)](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.7.0-rc1.2), `v0.7.0-rc1.2` | Dec 6, 2026 | Previous release candidate. Two images: Full (about 7.2 GB, four parts) and Lite (about 2.1 GB, two parts). CI booted both in QEMU. The release also attaches the RC1.1 to RC1.2 in-place upgrade script. |
| [Version 1.0](https://github.com/venuspcs/cyberdeck-os/releases/tag/v1.0.0), `v1.0.0` | Dec 8, 2026 | Latest download. No codename. Two images: Full (about 7.8 GB, four parts) and Lite (about 2.7 GB, two parts), built on the maintainer's machine. Full is installed and running on the maintainer's desktop; other hardware is untested. Lite adds pulseaudio-utils and libcanberra-pulse. |
| [Beta 3.2](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.2-beta3.2), `v0.6.2-beta3.2` | Dec 5, 2026 | Previous pre-release. Built and checked in CI only; untested on real hardware. Two images: Full (about 7.2 GB, four parts) and Lite (about 1.8 GB, one part). Adds bug fixes from a clean Beta 3.1 install on an ASUS Vivobook S16 (installer network prompt, Artex and Project Nomad installer choices, newest published AIME in Full, signed shim and GRUB on the USB, Discover update defaults), optional installer pages (Gamer, AI Tools, Windows apps, Phone Link, Ham, Utilities, Creative / Media, and Minimal or Max Everything presets; nothing is preselected; apps download on first boot with a network), a Live (nouveau, Secure Boot) boot entry, LibreOffice Plasma controls on Full, the Oxygen sound theme, and a touchpad that turns off while a mouse is connected. An NVIDIA 7.x kernel CI job passed; that job does not change the ISO. Join steps: [docs/releases/beta3.2.md](releases/beta3.2.md). |

Earlier images stay on the releases page. A fresh install from the official ISO is the documented path for a new disk. There is no public in-place upgrade to download.

## Hardware

Apple Silicon is outside this project. The image you can download today is AMD64 (ordinary 64-bit PCs). ARM64, phones, tablets, and the Raspberry Pi are on hold. Per-device notes live under [devices/](../devices/README.md).

| Hardware | Image | Status |
| --- | --- | --- |
| PCs and laptops | AMD64 live and installer ISO, Full and Lite | Version 1.0 (latest download). Previous release candidate: Release Candidate 1.2. Earlier pre-releases: Beta 3.2 and Beta 3 (Scythe) |
| Generic UEFI laptops, desktops, and boards | One ARM64 image | On hold, planned for RC1 |
| PinePhone Pro, Librem 5, PineTab2 | Per-device ARM64 images, Plasma Mobile | On hold |
| Raspberry Pi 5 | Per-device ARM64 image | On hold |

The figures below are estimates. RC1 testing will confirm them. The full wording is in [HARDWARE.md](HARDWARE.md).

- **Bare minimum to boot and install:** a machine sold as 4 GB of RAM and 64 GB of disk. Basic use only. The installer stops a 32 GB disk or 2 GB of RAM.
- **Minimum:** a 64-bit 4-core Intel or AMD CPU from about 2015 or newer, 8 GB RAM, a 128 GB SSD not counting the library, a Vulkan-capable GPU, and UEFI firmware.
- **Recommended:** a 6- to 8-core Ryzen 5000 or Intel 11th gen or newer, 16 GB RAM, a 256 GB NVMe SSD, recent AMD, Intel, or NVIDIA RTX graphics, and TPM 2.0 with Secure Boot. Disk encryption in the public image is still a passphrase. TPM unlock is later.
- **Offline library:** a separate drive of 1 TB or larger. 4 TB is a comfortable size.
- x86 single-board computers such as the LattePanda use the AMD64 ISO.

### Tried on real machines

The full table, including Wi-Fi and audio columns, is in [HARDWARE.md](HARDWARE.md). Add a row with a [hardware test report](https://github.com/venuspcs/cyberdeck-os/issues/new?template=hardware_test_report.md). Short version:

| Machine | What was tried | Result |
| --- | --- | --- |
| Getac F110 G5 (rugged tablet, capacitive touchscreen, UEFI, NVMe) | Beta 3 test image, fresh Calamares install, 2 December 2026. The public ISO was not posted yet. | The first try failed at the bootloader step (`grubInstall: true` ran as the command `True`). After that setting was corrected in the live session, the install finished and the installed system booted. The published v0.6.0-beta3 ISO includes that fix. This exact published image has not been retested on this tablet. |
| Asus Vivobook S16 (M5606WA), Ryzen AI 9 HX 370, Radeon 890M, MT7922 | Beta 1 public ISO. Later, Beta 2 and a Beta 3 in-place upgrade from Beta 2 (2 December 2026). The upgrades were a maintainer script, not a GitHub Release. | Beta 1: live USB, install, installed boot, and Nomad first-boot completed with Secure Boot on. Beta 2 and the Beta 3 upgrade booted Plasma on Wayland. Wi-Fi was stable on WPA2 after the powersave fix on the Beta 2 upgrade. |
| AMD64 desktop, RTX 3060 Ti | Beta 2 in-place upgrade, and a Beta 3 in-place upgrade from Beta 2 on 2 December 2026. No public ISO for those upgrades. | Both booted. Plasma on Wayland, kernel 6.12, NVIDIA 550. No hardware result for the open 595 driver. |
| QEMU (BIOS and UEFI) | A local full ISO, not a published release. | Live session works on BIOS and UEFI (Plasma on Wayland). An erase install reaches the login screen under UEFI, and a snapshot shows in the GRUB menu. An alongside install left GRUB at a prompt. |
| Asus Vivobook S16, earlier images | Build 2, and a pre-fix ISO before that. | Build 2 installed and booted. Wi-Fi and Ethernet stayed up. The pre-fix ISO dropped Wi-Fi on a Starlink Mini 5 GHz network. Later images pin Debian 13 MediaTek firmware, turn off scan MAC randomization, use a stable connection MAC, and leave powersave off. |

Still unconfirmed on hardware: display scaling and refresh at 1440p and 4K, an encrypted (LUKS) install on a real NVMe drive, and Meshtastic with a radio attached.

## What's next

### Version 1.0

Version 1.0 has no codename. It is the latest download, [v1.0.0](https://github.com/venuspcs/cyberdeck-os/releases/tag/v1.0.0) (8 December 2026).

### Release Candidate 1.2

Release Candidate 1.2 is the previous release candidate, [v0.7.0-rc1.2](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.7.0-rc1.2).

### Beta 3.2

Beta 3.2 is the previous pre-release, [v0.6.2-beta3.2](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.2-beta3.2). The image has been built and checked in CI only and has not been tried on real hardware. The checklist in [BETA3.2.md](BETA3.2.md) applies. Join steps and checksums are in [releases/beta3.2.md](releases/beta3.2.md).

### Beta 3.1

Beta 3.1 is published as the previous pre-release [v0.6.1-beta3.1](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.1-beta3.1). Hardware testing is still open; the image has been tried in virtual machines only. The checklist in [BETA3.1.md](BETA3.1.md) applies to every ISO (Lite and Full) unless a line says otherwise. The planning list is in [BETA3.1-ISSUES.txt](BETA3.1-ISSUES.txt) and again in [ROADMAP.md](ROADMAP.md).

From the Getac F110 G5 Lite session, the list called for:

- Nomad fixes: install `docker-cli` with `docker.io` (Debian 13's `docker.io` package has no `docker` command), install nginx when it is missing, and restart the Nomad gate after the stack starts. The Project Nomad shortcut should open https://127.0.0.1:8443.
- Desktop fixes: GTK window buttons, the Screen Locking settings page, and a browser allow-list so Chrome, Brave, and Chromium can open Nomad's local http links.
- Run the Supply Depot tile fix again after setup, with the Meshtastic Web tile on port 9445.
- A PipeWire audio stack, power management, display settings, and the rest of a core Plasma set so Full matches what Lite already has.
- An on-screen keyboard (including the Qt5 piece that keeps it from crash-looping on Wayland).
- Login screen theme, Cyberdeck wallpaper, and the same wallpaper on the lock screen. `/var/lib/sddm` has to be owned by the `sddm` account.

New for 3.1, for tablets, keyboards, and mice:

- input-remapper, so a button on a keyboard, mouse, or tablet can be reassigned.
- piper and ratbagd for gaming mice, and solaar for Logitech devices.
- The KDE Drawing Tablet settings page, plus the Wacom input packages.

Also on the list:

- A shutdown hang. With Nomad running, shutdown can wait on leftover container processes until Ctrl+Alt+Del. The image sets a 15-second stop timeout. `docker.service` and `containerd.service` get 90 seconds so MySQL and Qdrant can finish. It does not `compose stop` Nomad, because those containers use `unless-stopped` and a manual stop leaves them down after reboot.
- Install Extras and a Nomad page inside the installer.
- A signed apt repository so machines can update without reflashing. It was not built for Beta 3. The workflow does not publish until a signing key is supplied outside the repository, and GitHub Pages stays off.
- A Secure Boot Machine Owner Key step for VirtualBox in Install Extras. The branch already has a menu tool that signs VirtualBox and NVIDIA modules with a key for that machine. The next reboot still enrolls the key on the blue screen.

Two Getac-only items are explicitly **not** in any build: the Getac P1 / three-dot key mapping, and the P1 lock script. A correctable NVMe error at shutdown on that tablet was seen and left alone.

### Flipper Zero, Arduino, and ESP32

Beta 3.1 includes Arduino IDE 2, arduino-cli, PlatformIO, qFlipper, ufbt, esptool, avrdude, and serial terminals in the ISO. See [BETA3.1.md](BETA3.1.md). Further device tools on the AIME side are still planned under the bigger next build on the [AIME overview](../packages/aime/OVERVIEW.md).

### After Beta 3

[ROADMAP.md](ROADMAP.md) still calls for, in order:

1. A generic ARM64 UEFI image for laptops, desktops, and boards. On hold, planned for RC1. Same desktop idea as the AMD64 image. It is not a phone image and it is not the Raspberry Pi 5 image.
2. The first phone or tablet image, one of PinePhone Pro, Librem 5, or PineTab2, using Plasma Mobile.
3. The other two handhelds, and a Raspberry Pi 5 image (KDE Plasma on Wayland).

Other ARM boards (Orange Pi, Rock Pi, and the like) through Armbian are planned for version 1.0. Version 1.0 (no codename) shipped for AMD64 on 8 December 2026. Files larger than 2 GB are still planned to be mirrored on SourceForge. Pi 4 is named with Pi 5 as on hold until RC1.

## Principles

- **Offline first.** The system exists to carry a library you can use on this computer. Nomad does not download container images until you agree. Ollama is not exposed on the network.
- **Privacy.** A location used to switch Daybreak and Nightwatch at sunrise and sunset stays on the machine. Remote Nomad and Open WebUI ask for your own account, over HTTPS, and the public internet is blocked from those ports, on IPv4 and IPv6. Bug reports should leave out passwords, tokens, Wi-Fi names, and hardware addresses. Beta 3's release notes also say personal names, handles, and payment links were removed from the project files.
- **Lean and free.** The image is the baseline in the spec. Anything else is something you install, from the terminal, from Nomad, from Flatpak, or from Install Extras. The OS is free to use. Code and scripts are GPLv3 ([LICENSE](../LICENSE)). Documentation is CC BY 4.0 ([LICENSE-docs](../LICENSE-docs)).
- **You choose the risky parts.** Full-disk encryption is optional and uses a passphrase you write down. Secure Boot can stay on from Beta 1 forward, with the factory keys. Do not clear those keys.

## Report a bug or test a machine

Hardware reports and the How-To are the most useful help right now. Read [CONTRIBUTING.md](../CONTRIBUTING.md) before you send a change. The [Code of Conduct](../CODE_OF_CONDUCT.md) applies.

- Open a GitHub Issue: <https://github.com/venuspcs/cyberdeck-os/issues>
- Bug form: <https://github.com/venuspcs/cyberdeck-os/issues/new?template=bug_report.yml>
- Hardware report (after you try an image): <https://github.com/venuspcs/cyberdeck-os/issues/new?template=hardware_report.yml>
- Hardware test report, the table in [HARDWARE.md](HARDWARE.md): <https://github.com/venuspcs/cyberdeck-os/issues/new?template=hardware_test_report.md>
- Feature request: <https://github.com/venuspcs/cyberdeck-os/issues/new?template=feature_request.md>

Include the version from `cat /etc/os-release`, or the release tag you installed, and whether you were in the live session or on an installed disk. Leave out passwords, API keys, tokens, serial numbers, and network names.

A security hole goes in a private advisory, not a public issue: <https://github.com/venuspcs/cyberdeck-os/security/advisories/new>. That path is the one in [SECURITY.md](../SECURITY.md).
