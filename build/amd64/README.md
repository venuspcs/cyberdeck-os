# build/amd64/

Debian live-build configuration for the AMD64 hybrid ISO (UEFI and BIOS).

```sh
sudo scripts/build-amd64.sh lite
sudo scripts/build-amd64.sh ci
sudo scripts/build-amd64.sh full
```

`lite` is the small live image: Plasma, Calamares, repair tools, zram, Brave, and the AIME shortcut. It uses `apt` without recommended packages and xz squashfs. `ci` is the previous middle profile (Plasma, Calamares, Snapper, Docker, ufw, Firefox ESR). `full` adds the rest of the Debian packages named in the spec (codecs, VLC, LibreOffice, Mesa/Vulkan, the NVIDIA driver, Flatpak, and the ham/SDR tools) and keeps gzip compression.

Every AMD64 image is a hybrid ISO: legacy BIOS (ISOLINUX/syslinux), 64-bit UEFI through Debian's signed shim and GRUB, and a 32-bit `bootia32.efi`. The kernel package is Debian's generic amd64 build (x86-64 v1). The menu has a Live (safe graphics) entry (`nomodeset`) and a failsafe entry. This boot work is not applied to ARM64 or Raspberry Pi images.

The last measured `full` ISO, before the shared boot packages, was `cyberdeck-os-amd64-amd64.hybrid.iso` at 3992977408 bytes.

The backports kernel pin, Calamares settings, and first-boot scripts are copied into the image tree by `auto/config` from `packages/amd64/`, `installer/`, and `firstboot/`.

GitHub Actions (`.github/workflows/build-amd64.yml`) builds `lite` and `full` on push, then boots each ISO in QEMU with SeaBIOS, OVMF, and OVMF Secure Boot. A workflow dispatch can select `lite`, `ci`, or `full`. The job uploads the ISO and a SHA256 file. The checksum step writes `SHA256SUMS` as root, because the ISO build does.

`full` installs `meshtasticd` from the Meshtastic OBS repository for Debian 13 and the Jellyfin Desktop Flatpak from Flathub. Daybreak, Nightwatch, the Welcome app, the Control Panel, and the Field Dashboard are stubs. See the TODO files those directories install into `/usr/share/doc/cyberdeck-os/`.

## What was built and booted

The `full` profile produced `cyberdeck-os-amd64-amd64.hybrid.iso`, 3992977408 bytes.

```
4d1a64bf8b7652401d24b3a4f1f87afd1f0fa4c85d10ecd91a86fe54462ecdc4
```

That image contains the backports kernel `7.3.4+deb13-amd64`, `meshtasticd`, and `org.jellyfin.JellyfinDesktop`. QEMU checks on it:

- The live session is KDE Plasma Wayland and shows an **Install Cyberdeck OS** icon. Calamares opens on Xwayland after the branding file includes a `style` map and the desktop launcher starts Calamares with `QT_QPA_PLATFORM=xcb`. The wizard was walked with Alt+N through Welcome, Location (New York), Keyboard (English US), and Partitions.
- On a 20 GiB GPT disk that already has a 4 GiB ext4 partition, the partition page offers **Erase disk** and **Manual partitioning**, labels the disk GPT, and draws the existing `vda1` ext4 next to free space. It does not offer a separate Install alongside radio for that disk.
- A scripted alongside install on a 40 GiB disk left the existing ext4 partition in place (`keep-me` was read back from GRUB) and created an EFI system partition plus a Btrfs root. Snapper's install snapshot was created. The removable GRUB image dropped to a `grub>` prompt instead of the menu.
- `cyberdeck-autoinstall` (erase) wrote a GPT disk that boots under OVMF to the SDDM greeter, Plasma Wayland. Snapper created the install snapshot. After `apt-get install --reinstall ncurses-base`, GRUB's **Cyberdeck OS snapshots** menu listed the install snapshot and the before-apt snapshot.

The completed GitHub Actions build of this tree before the Calamares launcher fix is run [45839014847](https://github.com/venuspcs/cyberdeck-os/actions/runs/45839014847). Its ISO checksum is `fc84c567536f591e944335156e28c34b7eecc6601164663f4e9f19c43a09d010`. A later commit fixes the Calamares branding and launcher; that run is a separate rebuild.

Requirements: [docs/SPEC.md](../../docs/SPEC.md). Milestone: [docs/ROADMAP.md](../../docs/ROADMAP.md), milestone 1.
