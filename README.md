# Cyberdeck OS

Cyberdeck OS is a lean, open-source Linux distribution for cyberdecks. Richard Colbert, a disabled Navy veteran ([@VeteranPrepper](https://x.com/VeteranPrepper) on X, [@Disabled_Vet_72](https://www.youtube.com/@Disabled_Vet_72) on YouTube), is building it for anyone who wants a deck that can carry an offline library.

The system is a Debian 13 live and installable OS. Its job is to run Project Nomad, an offline knowledge server made of Docker apps (Kiwix, Jellyfin, Open WebUI with Ollama, Meshtastic Web, and the rest of the Nomad set), and nothing extra. Anything beyond the baseline in the spec is installed from the terminal, from Nomad, or from Flatpak. Welcome can also install ROCm or CUDA when that hardware is present. Those two stacks are not part of the image. The OS is free to use. Donations are welcome and never required.

**Status: Beta 1 (Plow) build 3 is for hardware testing.** The public pre-release is held until that test is signed off. There is no download on the Releases page yet.

## Cyberdeck OS Beta 1 "Plow"

Build 3 is the image under test. It boots with Secure Boot on and the factory Microsoft keys, through Debian's signed shim. The live desktop has one Install Cyberdeck OS icon. The notes below are what that image contains. The install steps are ready for the day the release is public.

### New features

- **Multi-WAN load balancing (headline).** Wired Ethernet, Wi-Fi, and a USB tether can be up together. New connections are spread across the healthy links. It is on by default. This is per-flow routing, not single-stream bonding: one download stays on one link, and two downloads can use two links. `cyberdeck-multiwan status` shows the choice. Turn it off with `sudo cyberdeck-multiwan off`, or set `ENABLED=no` in `/etc/cyberdeck/multiwan.conf`. A VPN that owns the default route is left alone.
- **Meshtastic web on port 9443.** `meshtasticd` serves https://localhost:9443 with a certificate it creates the first time it starts. Accept that certificate once. The TCP API stays on port 4403. Both are reachable from this computer and the local network, and the firewall drops them from the public internet. The optional Supply Depot Meshtastic page is on port 9445 so it does not take 9443. MeshCore Web, when its image can be pulled, is on 9444.
- **Power profiles.** Plugged in is Performance. On battery is Balanced. Low battery is Power Saver, and the panel dims.
- **Ocean sound theme.** Ocean is the sound theme for the live session and for a new account, including login and logout, when that account has not picked a different theme.
- **Boot screens.** The live splash says Cyberdeck OS Beta 1 (Plow) and sits above the menu. GRUB uses the Cyberdeck theme at 1024x768, waits 15 seconds, and the countdown is readable. The installed system uses that theme too.
- **Desktop icons.** The live desktop has the manual and Install Cyberdeck OS. The installed desktop has the manual, Install Extras, Project Nomad Setup, and Open WebUI.

Also in this image: the Daybreak and Nightwatch photographs as the wallpapers, the live account and the host name `cyberdeck`, Num Lock on, Visual Studio Code filed under Development, LibreOffice as the default for office documents, a Conky on/off switch, and a Blowfish KWallet.

### Fixes

- Supply Depot pulls each image on its own and retries it, so one registry refusal does not cancel the rest. It keeps meshcore-web. It waits for Nomad admin on port 8080. If an old MySQL folder was created with a different password, setup reuses the saved password or prints a one-line command to move that folder aside. The password file is read as data. It is not executed.
- Install Extras and Project Nomad Setup open a terminal and run the real `/usr/sbin` programs with pkexec, so the desktop can find them.
- Secure Boot is no longer described as experimental. It can stay on. On the ASUS Vivobook S16 test machine, if the USB will not start with Secure Boot on, temporarily turn off the other boot entries or use the F8/Esc boot menu. On that machine those entries come back after install.
- The installers print each step, and they wait if another installer holds the package lock.
- The NVIDIA 550 driver is removed and is not installed. It does not build on the 7.3 kernel. A working NVIDIA driver is not part of Beta 1.

### Security

- Nomad admin on this computer stays http://127.0.0.1:8080 with no password. From another computer on the local network it is https://&lt;this-computer&gt;:8443. Sign in with a Cyberdeck account that can use sudo, or one in the `cyberdeck-admin` group. That is the same password as the desktop login.
- Open WebUI uses that same login at https://127.0.0.1:3443, including on this computer, because that is how it learns who you are. The desktop icon opens that address. The proxy fills in your account and throws away a copy of that header sent by the browser. The first administrator to open it becomes the WebUI admin. Later accounts wait for approval.
- The account created at install is not in the `docker` group. Docker asks for the administrator password. Nomad Setup, Install Extras, and the other administrator tools still run that way.
- Meshtastic, Nomad, and the other published service ports are limited to the local network on IPv4 and IPv6. The public internet is blocked. The host firewall allows 192.168.0.0/16 and 10.0.0.0/8, not the whole 172.16.0.0/12 range. The rules are put back after Docker starts, and an old address is removed when the network prefix changes. One IPv6 address is not widened into a `/64`.
- fail2ban watches repeated password failures on the gate.
- Only root and the web server user can reach Open WebUI's private port on this computer, so another local program cannot forge the login header.
- Container images are not downloaded until you agree. After you have agreed, the localhost-only binds are applied again when the computer boots.

### Next up

**Beta 2:** Ask Cyberdeck AI, a Security Center, a Welcome wizard, disk encryption with TPM2, an NVIDIA driver that builds on this kernel, touch features, and balenaEtcher.

**RC1:** gaming, Windows apps, Android, and ARM64, including Raspberry Pi.

**Version 1.0** is aimed at before Christmas 2026.

Those later items are the plan. They are not in Beta 1.

## Install

When the release is public, download `cyberdeck-os-amd64-amd64.hybrid.iso.part-aa`, `part-ab`, `part-ac`, and `SHA256SUMS`. Put them in one folder. That download is not up yet.

Linux:

```sh
sha256sum -c SHA256SUMS
cat cyberdeck-os-amd64-amd64.hybrid.iso.part-* > cyberdeck-os-amd64-amd64.hybrid.iso
sha256sum -c SHA256SUMS
```

The ISO line fails until you join the parts. The second check should print `OK`.

Windows PowerShell, in that folder. Repeat the hash command for `part-ab` and `part-ac`. PowerShell prints uppercase. `SHA256SUMS` is lowercase. They are the same value.

```powershell
Get-FileHash -Algorithm SHA256 .\cyberdeck-os-amd64-amd64.hybrid.iso.part-aa
cmd /c copy /b cyberdeck-os-amd64-amd64.hybrid.iso.part-aa+cyberdeck-os-amd64-amd64.hybrid.iso.part-ab+cyberdeck-os-amd64-amd64.hybrid.iso.part-ac cyberdeck-os-amd64-amd64.hybrid.iso
Get-FileHash -Algorithm SHA256 .\cyberdeck-os-amd64-amd64.hybrid.iso
```

1. Write the joined ISO to an 8 GB or larger USB. This erases the USB. Use balenaEtcher, Rufus in DD Image mode, or `dd`. If the stick is already a Ventoy disk, copy the ISO onto it.
2. Boot the USB in UEFI or legacy BIOS. Secure Boot can stay on. On the ASUS Vivobook S16, if the USB will not start, temporarily turn off the other boot entries or use the F8/Esc menu. On that test machine those entries come back after install.
3. The live desktop signs in by itself as `cyberdeck`. Open **Install Cyberdeck OS**. Back up your files first.
4. After the first login, Project Nomad Setup asks before it downloads anything. On this computer Nomad is http://127.0.0.1:8080 with no password. From another computer on the LAN, Nomad is https://&lt;this-computer&gt;:8443 and Open WebUI is port 3443. Sign in with the account you created.

Tested it? [Tell us how it went](https://github.com/venuspcs/cyberdeck-os/issues/new?template=hardware_report.yml).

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
- Nomad admin stays on port 8080, Open WebUI on port 3000, and Ollama on localhost port 11434.
- Firefox ESR, Google Chrome (from Google's apt repository, installed when online), full media codecs, VLC, a Jellyfin client, LibreOffice, Flatpak with Flathub, firmware, Mesa/Vulkan, Meshtastic tools, and a ham/SDR set (GQRX, WSJT-X, Fldigi, CHIRP).
- A host firewall enabled by default.
- In-kernel AMD and Intel NPU support. The NVIDIA proprietary driver is included and turned on when a matching GPU is detected. ROCm and CUDA are offered from Welcome when that hardware is present, and they are not part of the image.
- An offline package cache on `/library`, a Cyberdeck Control Panel, and a low-power/solar mode toggle.
- Two themes, with working names Daybreak (light) and Nightwatch (dark). Each has its own rural homestead / off-grid wallpaper. Boot splash and login follow the selected theme. The theme can switch automatically at sunrise and sunset, by location or by set times.
- A red night-vision mode (red-only screen filter) and a high-contrast sunlight mode for outdoor screens.
- A Field Dashboard on the desktop, built as a KDE Plasma widget. Tiles can be added, removed, rearranged, and resized, with settings per tile: internal battery, multiple Bluetooth batteries, multiple Bluetooth solar charge controllers, drive space, Nomad status, Meshtastic node count, and GPS time. New BLE batteries and controllers are added as drivers.
- Offline OpenStreetMap maps, with tiles stored on `/library`.
- Custom boot splash, wallpaper, and logo. Artwork is not in the tree yet.
- Release codenames taken from homestead tools. Version 1.0 is Axe.
- A How-To guide, shipped offline as PDF, Kiwix ZIM, and ODT. The guide is outlined and not written yet.

## Supported hardware

Apple Silicon is outside this project. A supported install needs at least 256 GB of storage.

| Hardware | Architecture | Session | Image | Status |
| --- | --- | --- | --- | --- |
| PCs and laptops | AMD64 | KDE Plasma (Wayland) | Live and installer ISO | Beta 1 (Plow) build 3, not public yet |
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
| Asus Vivobook S16 (M5606WA) | AMD Ryzen AI 9 HX 370, Radeon 890M, MT7922 | Build 2 | Works | Works | Stable | Not reported | Installs and boots, feels fast, Wi-Fi and Ethernet stayed up, no Debian branding. Chrome, Discover, both kernels, and ufw were OK | [@VeteranPrepper](https://x.com/VeteranPrepper) |
| Asus Vivobook S16 (M5606WA) | AMD Ryzen AI 9 HX370, Radeon 890M | Cyberdeck OS Version 1 (Alpha), pre-fix ISO | Works | Works | Starlink 5 GHz fails | Unknown | MT7922 (`mt7921e`) on kernel `7.3.4+deb13` dropped every few minutes, then failed immediately at 802.11 authenticate on a Starlink Mini SSID (5 GHz, Ethernet plugged into that router, `CONN_FAILED`). Another SSID worked. The same laptop worked on Zorin OS and Linux Mint. The image after this report keeps MediaTek firmware on Debian 13, disables scan MAC randomization, uses a stable connection MAC, leaves powersave off, and lists the Debian 13 6.12 kernel on the GRUB menu. Branding, wallpaper, manual, and Nomad autorun issues were also found on the pre-fix ISO | [@VeteranPrepper](https://x.com/VeteranPrepper) |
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
- [Feature request](.github/ISSUE_TEMPLATE/feature_request.md)

## License

- Code, build configuration, and scripts: GNU General Public License v3. See [LICENSE](LICENSE).
- Project documentation, including this README, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, the Markdown under `.github/`, and [docs/](docs/README.md): Creative Commons Attribution 4.0 International. See [LICENSE-docs](LICENSE-docs).

## Support the Creator

Cyberdeck OS is free for anyone building a cyberdeck. If you want to support Richard Colbert:

- Cash App: <https://cash.app/$richardcolbert72>
- Venmo: <https://venmo.com/u/Richard-Colbert-17>
- X Money: visit [@VeteranPrepper](https://x.com/VeteranPrepper) on X and tap the $ icon

GitHub Sponsors is not set up yet. The funding links in this repository are the Cash App and Venmo URLs above.
