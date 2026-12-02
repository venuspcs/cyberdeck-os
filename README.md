# Cyberdeck OS

Cyberdeck OS is a lean, open-source Linux distribution for cyberdecks. the Cyberdeck OS maintainers, a disabled Navy veteran ([[handle removed]]([link removed]) on X, [[handle removed]]([link removed]) on YouTube), is building it for anyone who wants a deck that can carry an offline library.

The system is a Debian 13 live and installable OS. Its job is to run Project Nomad, an offline knowledge server made of Docker apps (Kiwix, Jellyfin, Open WebUI with Ollama, Meshtastic Web, and the rest of the Nomad set), and nothing extra. Anything beyond the baseline in the spec is installed from the terminal, from Nomad, or from Flatpak. Welcome can also install ROCm or CUDA when that hardware is present. Those two stacks are not part of the image. The OS is free to use. Donations are welcome and never required.

**Status: Beta 1 (Plow) is a public pre-release,** [v0.4.0-beta1](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.4.0-beta1). Beta 2 (Harrow) is a private test image on this branch. It is not tagged and not published.

## Beta 1 (Plow)

Build 3 boots with Secure Boot left on and the factory Microsoft keys. The USB and the installed system start from Debian's Microsoft-signed shim, then Debian's signed GRUB, then the signed kernel. An earlier image used unsigned GRUB as `BOOTX64.EFI`, and factory Secure Boot rejected that stick.

This image also adds automatic multi-WAN load balancing (Ethernet, Wi-Fi, and a USB tether share new connections; `cyberdeck-multiwan status`), Meshtastic web on https://localhost:9443, power profiles (plugged in Performance, battery Balanced, low battery Power Saver), the Ocean sound theme, a readable GRUB menu, and a corrected live splash. The live desktop has the manual, one Install Cyberdeck OS icon, and AIME - Offline AI Agent. The installed desktop has the manual, Install Extras, Project Nomad Setup, Open WebUI, and AIME - Offline AI Agent, and no installer icon. AIME itself is not installed. The shortcut opens the download page.

Nomad on this computer stays open at http://127.0.0.1:8080. From another computer on the local network it is https://&lt;this-computer&gt;:8443, and Open WebUI is https://127.0.0.1:3443 here and on port 3443 from the LAN. Both remote pages use your Cyberdeck login. The install account is not in the `docker` group. The NVIDIA 550 driver is not in this image.

ARM64 and Raspberry Pi support is on hold, planned for RC1. Ask Cyberdeck AI, a Security Center, TPM disk encryption, touch features, gaming, Windows apps, and Android are later images. Version 1.0 is aimed at before Christmas 2026.

## Install

Download every file from [Beta 1 (Plow)](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.4.0-beta1): `cyberdeck-os-amd64-amd64.hybrid.iso.part-aa`, `part-ab`, `part-ac`, and `SHA256SUMS`. The joined ISO is about 4.5 GB.

Linux, in the folder that contains the parts:

```sh
grep -F '.part-' SHA256SUMS | sha256sum -c -
cat cyberdeck-os-amd64-amd64.hybrid.iso.part-* > cyberdeck-os-amd64-amd64.hybrid.iso
sha256sum -c SHA256SUMS
```

The first check covers the parts. The ISO line fails until you join them. The second check covers the joined file.

Windows PowerShell, in that same folder:

```powershell
Get-FileHash -Algorithm SHA256 .\cyberdeck-os-amd64-amd64.hybrid.iso.part-aa
cmd /c copy /b cyberdeck-os-amd64-amd64.hybrid.iso.part-aa+cyberdeck-os-amd64-amd64.hybrid.iso.part-ab+cyberdeck-os-amd64-amd64.hybrid.iso.part-ac cyberdeck-os-amd64-amd64.hybrid.iso
Get-FileHash -Algorithm SHA256 .\cyberdeck-os-amd64-amd64.hybrid.iso
```

PowerShell prints the hash in uppercase. `SHA256SUMS` uses lowercase. They are the same value. Repeat `Get-FileHash` for `part-ab` and `part-ac`.

1. Write the joined ISO to an 8 GB or larger USB. This erases the USB. Use balenaEtcher, Rufus in DD Image mode, or `dd`. If the stick is already a Ventoy disk, copy the ISO onto it.
2. Boot the USB in UEFI or legacy BIOS. Secure Boot can stay on. On the ASUS Vivobook S16, if the USB will not start, temporarily turn off the other boot entries or use the F8/Esc menu. On that test machine those entries come back after install.
3. The live desktop signs in by itself as `cyberdeck`. Open **Install Cyberdeck OS**. Back up your files first.
4. After the first login, Project Nomad Setup asks before it downloads anything. Nomad on this computer is http://127.0.0.1:8080 with no password. From another computer on the LAN, use https://&lt;this-computer&gt;:8443 for Nomad and port 3443 for Open WebUI, and sign in with the account you created.

Checksum commands, firmware notes, and fixes are in [docs/INSTALL.md](docs/INSTALL.md).

The full locked spec is in [docs/SPEC.md](docs/SPEC.md). The milestone checklist is in [docs/ROADMAP.md](docs/ROADMAP.md).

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
- Custom boot splash, wallpaper, and logo. Artwork is not in the tree yet.
- Release codenames taken from homestead tools. Version 1.0 is Axe.
- A How-To guide, shipped offline as PDF, Kiwix ZIM, and ODT. The guide is outlined and not written yet.

## System requirements

These figures are estimates. RC1 testing will confirm them.

**Bare minimum to boot and install:** a machine sold as 4 GB of RAM and 64 GB of disk. That is basic use only. Turn off Ask Cyberdeck AI, Android, and modern games. The installer counts gibibytes and stops a little under those labels, so that machine still passes. A 32 GB disk or 2 GB of RAM does not.

**AMD64 boot:** the Lite and Full ISOs are hybrid images meant to start on x86-64 PCs from about 2009 through current machines, from USB or a disc, in legacy BIOS or UEFI, including Secure Boot and 32-bit UEFI. That rule does not apply to ARM64 or Raspberry Pi images.

**Minimum (all features work, a bit slower):** a 64-bit 4-core Intel or AMD CPU from about 2015 or newer; 8 GB RAM; a 128 GB SSD, not counting the offline library; a Vulkan-capable GPU (Intel HD 500 or newer, AMD GCN or newer, NVIDIA GTX 900 or newer); UEFI firmware.

**Recommended (smooth with Ask Cyberdeck AI, gaming, and Android):** a 6- to 8-core Ryzen 5000 or Intel 11th gen or newer; 16 GB RAM (the offline AI wants about 4–6 GB free); a 256 GB NVMe SSD; recent AMD or Intel graphics, or an NVIDIA RTX; TPM 2.0 and Secure Boot, which Beta 2 will use for disk encryption. This image's encryption is a passphrase.

**Offline library (Project Nomad):** a separate drive of 1 TB or larger. 4 TB is a comfortable size.

ARM64 and Raspberry Pi (Pi 4 and Pi 5) support is on hold, planned for RC1. Other ARM boards (Orange Pi, Rock Pi, and the like) through Armbian are planned for version 1.0. x86 single-board computers such as the LattePanda use this AMD64 ISO.

## Supported hardware

Apple Silicon is outside this project.

| Hardware | Architecture | Session | Image | Status |
| --- | --- | --- | --- | --- |
| PCs and laptops | AMD64 | KDE Plasma (Wayland, X11 on NVIDIA) | Live and installer ISO | Beta 1 (Plow) is public. Beta 2 (Harrow) is a private test |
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
| Asus Vivobook S16 (M5606WA) | AMD Ryzen AI 9 HX 370, Radeon 890M, MT7922 | Build 2 | Works | Works | Stable | Not reported | Installs and boots, feels fast, Wi-Fi and Ethernet stayed up, no Debian branding. Chrome, Discover, both kernels, and ufw were OK | [[handle removed]]([link removed]) |
| Asus Vivobook S16 (M5606WA) | AMD Ryzen AI 9 HX370, Radeon 890M | Cyberdeck OS Version 1 (Alpha), pre-fix ISO | Works | Works | Starlink 5 GHz fails | Unknown | MT7922 (`mt7921e`) on kernel `7.3.4+deb13` dropped every few minutes, then failed immediately at 802.11 authenticate on a Starlink Mini SSID (5 GHz, Ethernet plugged into that router, `CONN_FAILED`). Another SSID worked. The same laptop worked on Zorin OS and Linux Mint. The image after this report keeps MediaTek firmware on Debian 13, disables scan MAC randomization, uses a stable connection MAC, leaves powersave off, and lists the Debian 13 6.12 kernel on the GRUB menu. Branding, wallpaper, manual, and Nomad autorun issues were also found on the pre-fix ISO | [[handle removed]]([link removed]) |
| QEMU (BIOS and UEFI) | Virtual machine, no GPU | Local full ISO `4d1a64bf8b7652401d24b3a4f1f87afd1f0fa4c85d10ecd91a86fe54462ecdc4` | Works, BIOS and UEFI, Plasma Wayland | Erase install boots to SDDM under UEFI. Snapper snapshots appear in the GRUB menu after an update | n/a | n/a | Calamares opened after the launcher fix was applied in the live session. Install alongside kept an existing ext4 file, then GRUB stopped at a prompt | Project QEMU test |

## Roadmap

1. AMD64 live and installer ISO.
2. Generic ARM64 UEFI image.
3. The first phone or tablet image (PinePhone Pro, Librem 5, or PineTab2).

Further device images, including the Raspberry Pi 5, follow that first handheld image. Finished images will be published on GitHub Releases with SHA256 checksums. Files larger than 2 GB will also be mirrored on SourceForge. Numbered releases take a homestead-tool codename. Version 1.0 is Axe. GitHub Actions builds the AMD64 ISO. The checklist is in [docs/ROADMAP.md](docs/ROADMAP.md).

## Build the AMD64 image

The first image is an AMD64 hybrid ISO built with Debian live-build.

```sh
sudo scripts/build-amd64.sh ci
```

`full` is the image GitHub Actions builds. A live session of that profile was opened under QEMU and the Calamares partition page was screenshotted after the launcher fix was applied in the session. The ISO artifact from the run before that fix does not include it. `sudo scripts/build-amd64.sh ci` is the smaller profile used while bringing the build up. Details and the limits of that test are in [build/amd64/README.md](build/amd64/README.md).

## Repository layout

| Path | What it will hold |
| --- | --- |
| [build/](build/README.md) | live-build configuration, split by architecture |
| [installer/](installer/README.md) | Calamares configuration |
| [firstboot/](firstboot/README.md) | Welcome app, Nomad install, and `/library` drive setup |
| [dashboard/](dashboard/README.md) | Field Dashboard Plasma widget and device drivers |
| [packages/](packages/README.md) | Package lists for the image |
| [devices/](devices/README.md) | Per-device ARM images |
| [control-panel/](control-panel/README.md) | Cyberdeck Control Panel |
| [branding/](branding/README.md) | Daybreak and Nightwatch art, boot splash, login, and logo (assets later) |
| [scripts/](scripts/README.md) | Maintainer scripts, when there is something to automate |
| [docs/](docs/README.md) | Spec, roadmap, and the How-To guide |

Each of those directories currently contains a README and no build files.

## Contributing

The useful work right now is spec review, hardware reports, and writing the How-To. Build scripts, live-build config, and GitHub Actions workflows belong with the milestone that produces a real image.

Read [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md). Security reports go through [SECURITY.md](SECURITY.md).

Issue templates:

- [Bug report](.github/ISSUE_TEMPLATE/bug_report.md)
- [Hardware report](.github/ISSUE_TEMPLATE/hardware_report.md)
- [Hardware test report form](.github/ISSUE_TEMPLATE/hardware_report.yml)
- [Feature request](.github/ISSUE_TEMPLATE/feature_request.md)

## License

- Code, build configuration, and scripts: GNU General Public License v3. See [LICENSE](LICENSE).
- Project documentation, including this README, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, the Markdown under `.github/`, and [docs/](docs/README.md): Creative Commons Attribution 4.0 International. See [LICENSE-docs](LICENSE-docs).

## Support the Creator

Cyberdeck OS is free for anyone building a cyberdeck. If you want to support the Cyberdeck OS maintainers:

- Cash App: <[payment link removed]>
- Venmo: <[payment link removed]>
- X Money: visit [[handle removed]]([link removed]) on X and tap the $ icon

GitHub Sponsors is not set up yet. The funding links in this repository are the Cash App and Venmo URLs above.
