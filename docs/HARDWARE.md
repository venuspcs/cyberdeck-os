# Tested on (hardware)

## System requirements

These figures are estimates. RC1 testing will confirm them.

**Bare minimum to boot and install:** a machine sold as 4 GB of RAM and 64 GB of disk. That is basic use only. Turn off Ask Cyberdeck AI, Android, and modern games. The installer counts gibibytes and stops a little under those labels, so that machine still passes. A 32 GB disk or 2 GB of RAM does not. The check is the disk you install to, and the RAM the computer reports.

**Minimum (all features work, a bit slower):** a 64-bit 4-core Intel or AMD CPU from about 2015 or newer; 8 GB RAM; a 128 GB SSD, not counting the offline library; a Vulkan-capable GPU (Intel HD 500 or newer, AMD GCN or newer, NVIDIA GTX 900 or newer); UEFI firmware.

**Recommended (smooth with Ask Cyberdeck AI, gaming, and Android):** a 6- to 8-core Ryzen 5000 or Intel 11th gen or newer; 16 GB RAM (the offline AI wants about 4–6 GB free); a 256 GB NVMe SSD; recent AMD or Intel graphics, or an NVIDIA RTX; TPM 2.0 and Secure Boot. The public image's disk encryption is a passphrase. TPM unlock is later.

**Offline library (Project Nomad):** a separate drive of 1 TB or larger. 4 TB is a comfortable size.

ARM64 and Raspberry Pi (Pi 4 and Pi 5) support is on hold, planned for RC1. Other ARM boards (Orange Pi, Rock Pi, and the like) through Armbian are planned for version 1.0. x86 single-board computers such as the LattePanda use the AMD64 ISO.

AMD64 is the image under test. ARM64 and phone images are on hold.

Add a result by opening a [Hardware test report](https://github.com/venuspcs/cyberdeck-os/issues/new?template=hardware_test_report.md). Wi-Fi and audio stay "unknown" until someone on that machine has checked them.

| Device | CPU/GPU | Build/version | Live boot | Install | Wi-Fi | Audio | Notes | Tester |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Getac F110 G5 | Rugged tablet, capacitive touchscreen, UEFI, NVMe | Beta 3 (Scythe), fresh Calamares install, 2 December 2026. At the time of that test, the public ISO had not been posted yet. Test image after a live-session bootloader.conf correction | Not separately reported | Fresh install completed and the installed system booted | Not reported | Not reported | First attempt failed at the Calamares bootloader step (`grubInstall: true` ran as the command `True`). After that configuration was corrected in the live session, the install booted. The published v0.6.0-beta3 ISO includes that fix; this exact published image has not been retested on this tablet | Project maintainer |
| Asus Vivobook S16 (M5606WA) | AMD Ryzen AI 9 HX 370, Radeon 890M, MT7922 | Beta 3 (Scythe), in-place upgrade from Beta 2, 2 December 2026. No public ISO for that upgrade | Not part of this report | Upgrade booted | Not reported | Not reported | Maintainer in-place upgrade, no wipe. Not a GitHub Release package | Project maintainer |
| AMD64 desktop | RTX 3060 Ti | Beta 3 (Scythe), in-place upgrade from Beta 2, 2 December 2026. No public ISO for that upgrade | Not part of this report | Upgrade booted | Not reported | Not reported | Maintainer in-place upgrade, no wipe. Plasma Wayland on kernel 6.12 with NVIDIA 550. Open 595 is in the test branch; there is no hardware result for 595 | Project maintainer |
| Asus Vivobook S16 (M5606WA) | AMD Ryzen AI 9 HX 370, Radeon 890M, MT7922 | Beta 2 (Harrow), in-place upgrade, no public ISO | Not part of this report | Upgrade booted | Stable on WPA2 after the powersave fix | Not reported | Plasma Wayland works | Maintainer |
| AMD64 desktop | RTX 3060 Ti | Beta 2 (Harrow), in-place upgrade, no public ISO | Not part of this report | Upgrade booted | Not reported | Not reported | Plasma Wayland works on kernel 6.12 with NVIDIA 550 | Maintainer |
| Asus Vivobook S16 (M5606WA) | AMD Ryzen AI 9 HX 370, Radeon 890M, MT7922 | History: Build 2 | Works | Works | Stable | Not reported | Installs and boots, feels fast, Wi-Fi and Ethernet stayed up, no Debian branding. Chrome, Discover, both kernels, and ufw were OK. Audio was not in the report | Maintainer |
| Asus Vivobook S16 (M5606WA) | AMD Ryzen AI 9 HX370, Radeon 890M | History: Cyberdeck OS pre-fix ISO | Works | Works | Starlink 5 GHz fails | Unknown | MT7922 (`mt7921e`), kernel `7.3.4+deb13`, MediaTek firmware `20260916` (patch blob `20260724`). Wi-Fi dropped every few minutes. With Ethernet plugged into a Starlink Mini, that router's SSID failed at 802.11 SME authenticate on 5 GHz (`CTRL-EVENT-SSID-TEMP-DISABLED reason=CONN_FAILED`). Another SSID worked. The same laptop worked on Zorin OS and Linux Mint. NetworkManager was scanning with a random MAC and connecting with the permanent MAC. The image after this report pins `firmware-mediatek` to Debian 13 `20250410-2`, sets `wifi.scan-rand-mac-address=no` and `wifi.cloned-mac-address=stable`, keeps powersave off and `mt7921e disable_aspm=1`, and installs the Debian 13 6.12 kernel on the GRUB menu. WPA3 is not disabled globally; a mixed WPA2/WPA3 router can still be set to WPA2 (`wpa-psk`). Debian branding, wallpaper, the manual icon, and Nomad autorun also failed on the pre-fix boot. The firewall was on and looked right | Maintainer |
| QEMU (BIOS and UEFI) | Virtual CPU, no GPU | Local full ISO `4d1a64bf8b7652401d24b3a4f1f87afd1f0fa4c85d10ecd91a86fe54462ecdc4` | Works on BIOS and UEFI. The session is KDE Plasma on Wayland | Erase install reaches the SDDM greeter under UEFI. A snapshot taken before an apt reinstall shows in the GRUB snapshot menu | n/a | n/a | Calamares welcome, location, keyboard, and partition pages were screenshotted after the launcher fix was copied into that live session. A scripted alongside install left an existing ext4 file readable. That disk's GRUB stopped at a prompt instead of the menu | Project QEMU test |

The pre-fix ISO is the build a maintainer installed. It still showed Debian artwork and "Cyberdeck OS 13" because `VERSION_ID` was `13`. Wi-Fi on the MT7922 dropped, and the Starlink Mini SSID then failed at authenticate. The Version 1 (Alpha) identifier, homestead wallpapers, manual icon, Nomad autostart, Wi-Fi powersave and MAC settings, Debian 13 MediaTek firmware, and the 6.12 GRUB fallback are in the image built after that report. QEMU has no MT7922, so this row is not a pass or fail of the Starlink fix.
