# Roadmap

Cyberdeck OS is in public beta on AMD64. The product requirements are in [SPEC.md](SPEC.md). What the early full ISO did under QEMU is in [build/amd64/README.md](../build/amd64/README.md). AIME's versions and plans are in [packages/aime/OVERVIEW.md](../packages/aime/OVERVIEW.md).

A plain-language overview of Cyberdeck OS is in [OVERVIEW.md](OVERVIEW.md).

The checklists under the milestones are the original planning list. Those boxes were not reticked when Alpha 3 and Beta 1 shipped, so an empty box is not a claim that the public ISO lacks that item.

## Release track

- [x] **Alpha 3 (Hatchet)**, [v0.3.0-alpha3](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.3.0-alpha3). Public pre-release. The files stay published as an earlier image.
- [x] **Beta 1 (Plow)**, [v0.4.0-beta1](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.4.0-beta1). Earlier public ISO. The latest public download is Release Candidate 1.2, the previous release candidate.
- [x] **Beta 2 (Harrow).** In-place upgrade on the maintainer's test machines: an Asus Vivobook S16 (Ryzen AI 9 HX 370) and an AMD64 desktop with an RTX 3060 Ti. Both booted Plasma on Wayland. No public ISO, and no `v0.5.0-beta2` tag.
- [x] **Beta 3 (Scythe)**, [v0.6.0-beta3](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.0-beta3). Previous stable beta, with a Full and a Lite ISO.
- [x] **Beta 3.1**, [v0.6.1-beta3.1](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.1-beta3.1). Published as a pre-release for hardware testing on 5 December 2026, with a Full and a Lite ISO. Tested in QEMU only, and not tested on real hardware. The item list is in [BETA3.1-ISSUES.txt](BETA3.1-ISSUES.txt). The image summary and hardware checklist are in [BETA3.1.md](BETA3.1.md).
- [x] **Beta 3.2**, [v0.6.2-beta3.2](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.2-beta3.2). Published as a pre-release on 5 December 2026, with a Full and a Lite ISO. Bug fixes from the 5 December 2026 Vivobook install, plus the installer-options pages. Built and checked in CI only, including an NVIDIA 7.x kernel CI job that does not change the ISO, and not tested on real hardware. The list is in [CHANGELOG.md](../CHANGELOG.md). Join steps and checksums are in [releases/beta3.2.md](releases/beta3.2.md). The hardware checklist is in [BETA3.2.md](BETA3.2.md).
- [x] **Release Candidate 1.2 (Homestead)**, [v0.7.0-rc1.2](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.7.0-rc1.2). Previous release candidate, and the latest public download until Version 1.0 comes out. 6 December 2026, Full and Lite. ARM64 and Pi images come after AMD64 reaches 1.0.0.
- [ ] **After Beta 3.** Milestone 2 is a generic ARM64 UEFI image, on hold and planned for RC1. Milestone 3 is the first phone or tablet image (PinePhone Pro, Librem 5, or PineTab2). Milestone 4 is the other two handhelds and the Raspberry Pi 5.
- [ ] **Cyberdeck OS V1 (Coming 12/8/2026).** Version 1.0 has no codename.

## Milestone 0 — Planning baseline

- [x] Locked spec in `docs/SPEC.md`
- [x] This checklist
- [x] How-To outline and chapter stubs in `docs/guide/`
- [x] Directory skeleton with a README in each future work area
- [x] Contributing guide, code of conduct, security policy, issue templates, pull request template
- [x] `.gitignore` for live-build and image output
- [x] Homestead themes, Welcome, Field Dashboard, offline maps, and release codenames recorded in the spec
- [ ] Maintainer pass over the spec before any build config is added

## Milestone 1 — AMD64 live and installer ISO

The first image. A `full` hybrid ISO has been built. `build/amd64/README.md` records what QEMU actually showed, including Plasma, Calamares, and Snapper rollback. Acceptance for the milestone is still an ISO that boots to Plasma, runs Nomad, and installs with Calamares.

- [x] live-build configuration under `build/amd64/` (`ci` profile for the boot test and GitHub Actions, `full` profile for the rest of the Debian packages in the spec)
- [ ] Package lists under `packages/` for the baseline in the spec
- [x] Backported kernel selected, pinned, and named in `docs/SPEC.md`
- [ ] KDE Plasma on Wayland
- [ ] Firefox ESR, Chromium as a Flatpak, full media codecs, VLC, Jellyfin client, LibreOffice
- [ ] Flatpak with the Flathub remote
- [ ] `firmware-linux-nonfree` and common Wi-Fi, Bluetooth, and GPU firmware
- [ ] Mesa and Vulkan
- [ ] `meshtasticd` and Meshtastic web
- [ ] GQRX, WSJT-X, Fldigi, and CHIRP
- [x] Host firewall enabled by default, and the chosen implementation recorded in the spec
- [ ] NVIDIA proprietary driver included and enabled when a GPU is detected
- [ ] In-kernel AMD and Intel NPU support via the newer kernel
- [ ] Calamares launched from a desktop icon named Install Cyberdeck OS
- [ ] Erase disk, install alongside, and manual partitioning
- [ ] Optional full-disk encryption
- [ ] GPT on the install target, including disks larger than 2 TB, with one Btrfs root after the EFI System Partition
- [ ] Installer hard stop under a machine sold as 4 GB RAM and 64 GB disk; everyday minimum 8 GB RAM and a 128 GB SSD; recommended 16 GB RAM and a 256 GB NVMe SSD
- [ ] Snapshot before every update, and rollback from the boot menu (Snapper and grub-btrfs style)
- [ ] Welcome app: theme, `/library` drive, Wi-Fi (skippable), ROCm or CUDA when hardware is present (skippable), account password, then Project Nomad and its containers
- [ ] `/library` on the boot drive or on another drive, UUID mount, Docker ordered after that mount
- [ ] Nomad admin on port 8080, Open WebUI on port 3000, Ollama bound to localhost port 11434
- [ ] Offline package cache stored on `/library`
- [ ] Low-power/solar mode toggle
- [x] Daybreak (light) and Nightwatch (dark), each with its own homestead wallpaper, boot splash, and login screen
- [x] Automatic Daybreak/Nightwatch switching at sunrise and sunset, by location or by set times
- [ ] Red night-vision mode (red-only screen filter)
- [ ] High-contrast sunlight mode
- [ ] Offline OpenStreetMap viewer, tiles stored under `/library/maps`
- [ ] GitHub Actions workflow that builds this ISO
- [ ] GitHub Release with the ISO and a SHA256 checksum
- [ ] SourceForge mirror when the file is larger than 2 GB
- [ ] Theme art hooks. Final Daybreak and Nightwatch splash, wallpaper, login art, and the shared logo when the artwork exists

## Separate project — Cyberdeck Field Dashboard (add-on)

As of 6 December 2026 the Field Dashboard is its own future project, not part of the base OS or RC1. It ships later as an add-on installed and updated through Discover (the signed Cyberdeck apt/Flatpak repo), so it can land after Version 1.0.0 without a new ISO. Scope carried over from the old Milestone 1 lines:

- A Field Dashboard Plasma widget: add, remove, rearrange, and resize tiles, with per-tile settings.
- Tiles for internal battery, multiple BLE batteries, multiple BLE solar controllers, drive space, Nomad status, Meshtastic node count, and GPS time.
- A driver model so a new BLE battery or charge controller is a new plugin. First controller drivers: Victron SmartSolar BLE, Renogy BT-1, Renogy BT-2, EPEver.

## Milestone 2 — Generic ARM64 UEFI image

One image for ARM64 laptops, desktops, and boards that boot UEFI. Same desktop and installer behavior as milestone 1, adapted to UEFI ARM64. This image is not a phone image and it is not the Raspberry Pi 5 image.

- [ ] live-build (or the equivalent image config) under `build/arm64/`
- [ ] Boot to KDE Plasma on Wayland
- [ ] Calamares install path, GPT, Btrfs root, snapshots, and rollback
- [ ] Welcome, themes, and offline maps carried over from milestone 1
- [ ] GitHub Release with SHA256, and a SourceForge mirror when the file is larger than 2 GB

## Milestone 3 — First phone or tablet image

One device from this set: PinePhone Pro, Librem 5, PineTab2. Plasma Mobile. Use postmarketOS device support where it fits.

- [ ] Device chosen and named in `docs/SPEC.md` and in `devices/<device>/`
- [ ] Image boots to Plasma Mobile on that device
- [ ] Nomad and `/library` behavior adapted to that device's storage
- [ ] Boot-menu rollback path documented for that device's bootloader
- [ ] GitHub Release with SHA256, and a SourceForge mirror when the file is larger than 2 GB

## Milestone 4 — Remaining device images

- [ ] The two handhelds not built in milestone 3
- [ ] Raspberry Pi 5 image, KDE Plasma on Wayland, under `devices/raspberry-pi-5/`
- [ ] Each image released with a SHA256 checksum, and a SourceForge mirror when the file is larger than 2 GB

## Spec items that span milestones

These are part of the spec. They land with the earliest milestone that can carry them, and they apply to later images.

- [ ] How-To guide written in `docs/guide/`
- [ ] Guide exported to PDF, Kiwix ZIM, and ODT, and included for offline reading
- [ ] Cyberdeck Control Panel (update, repair, backup, drive health, move `/library`, restart Nomad, theme and display modes)
- [ ] Final Daybreak and Nightwatch artwork, plus the shared logo, in `branding/`
- [ ] Cyberdeck OS V1 (Coming 12/8/2026). Version 1.0 has no codename. Alpha, Beta and Release Candidate builds take homestead-tool codenames

## ARM64 graphics (notes only)

Beta 2 does not build an ARM image. When that work starts, the GPU stacks to plan for are:

- Raspberry Pi: the Pi V3D driver.
- Panfrost, Lima, and Freedreno in Mesa, for Mali and Adreno.
- Qualcomm Snapdragon X Elite firmware.
- NVIDIA Jetson and Orin, and the GB10 DGX Spark open kernel modules, plus CUDA for arm64.

## Explicitly later

## Beta 3.1 list

```text
Cyberdeck OS Beta 3.1 list
All items below apply to every ISO flavor (Lite and Full) unless noted.
Full builds from packages/amd64/ci.list.chroot, Lite from lite.list.chroot. Add each
package to both. Items marked "in Beta 3" are already in the Beta 3 Lite image, so 3.1
only has to bring Full up to match (and fix what Beta 3 got wrong).

From the Getac F110 G5 Lite test session
- Nomad: install docker-cli with docker.io (trixie's docker.io has no `docker` command).
- Nomad: install nginx when missing, disable the stock site, reset and restart
  cyberdeck-nomad-gate and its auth service after the stack starts.
- Project Nomad shortcut opens https://127.0.0.1:8443 (the TLS gate).
- GTK window buttons: kde-config-gtk-style plus gtk-decoration-layout=icon:minimize,maximize,close
  in /etc/gtk-3.0 and /etc/gtk-4.0 settings.ini.
- kde-config-screenlocker (Screen Locking settings page).
- Browser policy HttpAllowlist [127.0.0.1, localhost, [::1]] for Chrome, Brave and Chromium
  so Nomad's http app links open.
- Nomad: run the Supply Depot tile fix again after the admin answers and the services table
  is seeded; Meshtastic Web tile on port 9445.
- PipeWire audio stack: pipewire, pipewire-pulse, pipewire-alsa, wireplumber, plasma-pa,
  alsa-utils, alsa-ucm-conf, firmware-sof-signed.
- powerdevil and kscreen, plus the rest of the core Plasma audit below.
- On-screen keyboard: maliit-keyboard, qtwayland5 (the Qt5 keyboard crash-loops on KWin
  Wayland without it), hunspell-en-us, and kwinrc [Wayland] InputMethod=
  /usr/share/applications/com.github.maliit.keyboard.desktop in the skel/default kwinrc.
  Beta 3 Lite may lack qtwayland5 depending on build.
- SDDM: sddm-theme-breeze and kde-config-sddm, a build check that
  /usr/share/sddm/themes/breeze/Main.qml exists, and /var/lib/sddm owned by sddm:sddm
  (install -d -o sddm -g sddm /var/lib/sddm /var/lib/sddm/.config at install, first boot,
  image hook, and a tmpfiles.d entry).
- SDDM theme.conf.user with the Cyberdeck wallpaper, and the lock screen on the same wallpaper.
- Core Plasma audit (compared with plasma-desktop's Depends/Recommends in trixie).
  Added: powerdevil kscreen bluedevil kinfocenter xdg-desktop-portal-kde
  xdg-desktop-portal-gtk plasma-systemmonitor ksystemstats kio-extras kmenuedit upower
  kwin-x11 kwrited ksshaskpass breeze-gtk-theme kio-fuse plasma-disks.
  Debatable, not added: plasma-firewall, plasma-vault, plasma-welcome, plasma-thunderbolt,
  kgamma, khelpcenter, kde-baseapps, libpam-fprintd, libpam-kwallet5,
  plasma-browser-integration, fonts-noto, fonts-hack, ibus-data.
- Full: check its manifest for every package above; ci.list.chroot does not name most of them.

New for 3.1: button programming for tablets, keyboards and mice
- input-remapper (GUI remapper for any keyboard, mouse or tablet button) with its service
  enabled (input-remapper.service via the package; enable it in the image).
- piper and ratbagd (gaming mice).
- solaar (Logitech devices).
- KDE Drawing Tablet settings page: kde-config-tablet (Plasma 6 tablet KCM) plus
  xserver-xorg-input-wacom and libwacom-common.
  All of these exist in trixie. (libratbag-tools does not; ratbagd is the package.)

Shutdown and reboot hang (Lite with Nomad, all ISOs)
- systemd-shutdown waits on "(python), (s6-svscan), (s6-svscan)", leftover Nomad container
  processes, until Ctrl+Alt+Del is pressed.
- Ship /etc/systemd/system.conf.d/10-cyberdeck-shutdown.conf with [Manager]
  DefaultTimeoutStopSec=15s.
- Do not `docker compose stop` Nomad at shutdown. The compose projects use
  `restart: unless-stopped`. A manual stop marks the containers stopped, so
  Nomad, Open WebUI, and the Nomad Ollama stay down after every reboot.
  dockerd already stops running containers with their own stop timeouts.
  Exempt docker.service and containerd.service from the 15s cap with
  TimeoutStopSec=90 so MySQL and Qdrant can finish. Docker CE ships
  docker.service with KillMode=process, not control-group, so stopping
  the unit does not by itself kill container shims. dockerd is what
  stops the containers during that 90 seconds.
- Seen on the Getac and left alone, with no kernel parameters added: a correctable NVMe
  PCIe RxErr at shutdown (harmless) and "watchdog did not stop".

Other 3.1 work
- Install Extras and Nomad page inside the installer.
- Signed apt repository (apt-repo workflow). Not built for Beta 3.
- Secure Boot key (MOK) step for VirtualBox in Install Extras.

Getac-only, NOT in any build
- The Getac P1 / three-dot hwdb key mapping.
- The P1 lock script.
```
