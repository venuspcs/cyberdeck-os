# Roadmap

Cyberdeck OS Version 1.0 is out for AMD64 (Full and Lite), built on Debian. Version 2.0 is next. The product requirements are in [SPEC.md](SPEC.md). What the early full ISO did under QEMU is in [build/amd64/README.md](../build/amd64/README.md). AIME's versions and plans are in [packages/aime/OVERVIEW.md](../packages/aime/OVERVIEW.md).

A plain-language overview of Cyberdeck OS is in [OVERVIEW.md](OVERVIEW.md).

The checklists under the milestones are the original planning list. Those boxes were not reticked when Alpha 3 and Beta 1 shipped, so an empty box is not a claim that the public ISO lacks that item.

## Release track

- [x] **Alpha 3 (Hatchet)**, [v0.3.0-alpha3](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.3.0-alpha3). Public pre-release. The files stay published as an earlier image.
- [x] **Beta 1 (Plow)**, [v0.4.0-beta1](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.4.0-beta1). Earlier public ISO. The latest download is Version 1.0.
- [x] **Beta 2 (Harrow).** In-place upgrade on the maintainer's test machines: an Asus Vivobook S16 (Ryzen AI 9 HX 370) and an AMD64 desktop with an RTX 3060 Ti. Both booted Plasma on Wayland. No public ISO, and no `v0.5.0-beta2` tag.
- [x] **Beta 3 (Scythe)**, [v0.6.0-beta3](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.0-beta3). Previous stable beta, with a Full and a Lite ISO.
- [x] **Beta 3.1**, [v0.6.1-beta3.1](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.1-beta3.1). Published as a pre-release for hardware testing on 5 December 2026, with a Full and a Lite ISO. Tested in QEMU only, and not tested on real hardware. The item list is in [BETA3.1-ISSUES.txt](BETA3.1-ISSUES.txt). The image summary and hardware checklist are in [BETA3.1.md](BETA3.1.md).
- [x] **Beta 3.2**, [v0.6.2-beta3.2](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.2-beta3.2). Published as a pre-release on 5 December 2026, with a Full and a Lite ISO. Bug fixes from the 5 December 2026 Vivobook install, plus the installer-options pages. Built and checked in CI only, including an NVIDIA 7.x kernel CI job that does not change the ISO, and not tested on real hardware. The list is in [CHANGELOG.md](../CHANGELOG.md). Join steps and checksums are in [releases/beta3.2.md](releases/beta3.2.md). The hardware checklist is in [BETA3.2.md](BETA3.2.md).
- [x] **Release Candidate 1.2 (Homestead)**, [v0.7.0-rc1.2](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.7.0-rc1.2). Previous release candidate. 6 December 2026, Full and Lite. ARM64 and Pi images come after AMD64 reaches 1.0.0.
- [ ] **After Beta 3.** Milestone 2 is a generic ARM64 UEFI image, on hold and planned for RC1. Milestone 3 is the first phone or tablet image (PinePhone Pro, Librem 5, or PineTab2). Milestone 4 is the other two handhelds and the Raspberry Pi 5.
- [x] **Version 1.0**, [v1.0.0](https://github.com/venuspcs/cyberdeck-os/releases/tag/v1.0.0). Latest download. 8 December 2026, Full and Lite. No codename.
- [ ] ~~**Version 1.1**~~ **Folded into Version 2.0** (decided 12 December 2026). There is no separate 1.1 release. Its unshipped items are listed under [Cyberdeck OS Version 2](#cyberdeck-os-version-2).
- [ ] **Version 1.5 (Private).** When the Version 2.0 build starts, it is built first as "1.5 Private" so it can be tested before the full Version 2.0 public release. Not started. On hold until the [gate](#the-gate) is met. The plan is to build it the weekend after CyberShield and CyberNAS are published.
- [ ] **Version 2.0.** The full public release, after "1.5 Private" has been tested. It ships with WINE preinstalled, so a Windows .exe opens with a double-click. Not started. On hold until the [gate](#the-gate) is met.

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
- [x] Version 1.0 (8 December 2026) has no codename. Alpha, Beta and Release Candidate builds take homestead-tool codenames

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

## Cyberdeck OS Version 2

_Added 12 December 2026, updated 12 December 2026 with the decisions on the review items. Cyberdeck OS is built on Debian. Version 2.0 is the next Cyberdeck OS release after Version 1.0, on AMD64, with a Lite and a Full ISO. Version 1.1 is folded into Version 2.0, so there is no separate 1.1 release._

**Build order.** When the Version 2.0 build starts, it is built first as **"1.5 Private"**, so it can be tested before the full **Version 2.0** public release.

### Where the three gate projects stand

Updated 15 December 2026.

- **AIME 3.0.** Released 14 December 2026 as [aime-v3.0.0](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v3.0.0). The gate for AIME is met. Its roadmap is in [packages/aime/ROADMAP.md](../packages/aime/ROADMAP.md).
- **CyberShield.** In progress. Test builds are planned for 15 December and the first public release for 16 December 2026. Repo: [venuspcs/cybershield](https://github.com/venuspcs/cybershield).
- **CyberNAS.** In progress. Tests are planned for 17 December and the first public release for 18 December 2026. Repo: [venuspcs/cybernas](https://github.com/venuspcs/cybernas).

Those dates are plans, not promises. If a project needs more testing, it waits.

### The gate

**No work goes into Cyberdeck OS builds until all three of these are ready: AIME 3.0, CyberNAS Version 1 (or higher), and CyberShield Version 1.0 (or higher).** Until then, both ISOs wait, and the feature list stays as written here.

### What Version 2 adds

- **AIME 3.0.** The Lite and Full Live images include AIME 3.0 with root, so it can test and repair a computer that won't boot. On an installed Lite system, AIME (sandboxed, no root) is offered in "Install Extras". On an installed Full system, AIME (sandboxed, no root) comes pre-installed.
- **CyberNAS.** CyberNAS Version 1 (or higher) is built into the Lite and Full Live images. On an installed Lite system it is offered in "Install Extras". On an installed Full system it comes pre-installed.
- **CyberShield.** CyberShield Version 1.0 (or higher) is in both the Lite and Full Live images. On an installed Lite system it is offered in "Install Extras". On an installed Full system it comes pre-installed.

CyberShield is a stand-alone Linux app, like AIME, that installs as a Flatpak on any Linux distribution that supports Flatpak. It is a firewall manager with intrusion detection and blocking. It runs ClamAV virus and malware scanning and removal, rootkit detection and removal (rkhunter or chkrootkit), and Proton VPN's free tier. It also scans incoming data as it arrives, including links you click, downloads and attacks.

### What leaves Cyberdeck OS because AIME 3.0 covers it

These come out of future builds once AIME 3.0 is released.

- Artex (security testing stack), replaced by AIME 3.0.
- REA and DeepSeek Harness (planned AI agents; never shipped).
- Node.js 24 as an "AI Tools" item. Debian's own nodejs stays under developer tools.
- The hardware-detect AI runtimes, n8n, the Grok Bot command-line tools, and the "AI Tools" installer page.
- Project Nomad's own containers (Ollama, qdrant, mysql, redis, dozzle) and nomad-compose.
- The Project Nomad Setup icon and launcher, the "Project Nomad" menu entries, and the Nomad setup and icon scripts.
- The Control Panel and Welcome tiles for Artex and Project Nomad.
- The NVIDIA Container Toolkit, which was only there so Nomad's containers could use the GPU.

### What else leaves Cyberdeck OS

Decided 12 December 2026.

- **All Project Nomad items.** Flatnotes, Homebox and FileBrowser are removed, along with every other Project Nomad item: the Nomad services, pages, tiles, shortcuts, setup scripts and login gate. Nothing from Project Nomad stays, including as a separate Install Extras item.
- **ClamAV and the ClamUI antivirus app, as Cyberdeck OS items.** CyberShield covers virus and malware scanning, so the separate ClamAV setup and the planned ClamUI pre-install go. ClamAV runs inside CyberShield.
- **The planned Cyberdeck Security Center.** It is obsolete because CyberShield and CyberNAS are being built, and they replace it.
- **fail2ban and WireGuard.** Both are removed from installed systems going forward.

### What moves into AIME 3.0

These leave Cyberdeck OS once AIME 3.0 can do the job itself.

- Foliate (ebook reader). AIME reads EPUB and PDF, and adds MOBI and AZW3.
- The GitHub Copilot extension for VS Code. AIME writes and checks code locally.
- Arduino IDE, arduino-cli, PlatformIO, avrdude, esptool and the serial monitors. AIME's planned Hardware tab installs them for the board it detects.
- ESP tools in Install Extras: esptool-js, ESP Flasher and ESPHome.
- KDiskMark. AIME already detects and ranks drives, and adds a drive speed test.
- QNVSM. AIME already reads the GPU, and adds a live GPU panel. nvidia-smi stays.
- Cyberdeck Toolkit Extras. AIME in the Live images (with root) gets a repair mode. The repair scripts and tools underneath stay.
- The ROCm or CUDA offer in Welcome. AIME's engine picker handles GPU setup.
- Ollama as an Install Extras item, and Nomad's separate copy. AIME installs, updates and bundles its own Ollama for offline use.
- "Ask Cyberdeck AI" / Cyberdeck Helper (planned). AIME answers Cyberdeck OS questions from the manual and notes.
- Project Nomad's library apps: Kiwix server and ZIMs, offline maps, ebooks, Supply Depot and "Install All Updates". AIME's Library reads and downloads these.
- LAN web chat. Open WebUI and its login gate are removed with Nomad, and AIME gets its own LAN web chat page with a PIN.

### Moves into CyberNAS

- Jellyfin streaming, VM creation and game servers from the NAS plan go inside CyberNAS, not AIME.

### Still under review

These are not decided yet.

- Lynis. Still **review**.
- nginx (from the "server and security services" bundle). Still **review**, except the copy that serves the Project Nomad login gate, which goes with Project Nomad.
- The cyberdeck-nas skeleton package. Still **review**. It may be replaced by CyberNAS.

### After Version 2.0: Windows too

From January 2027 the apps get Windows versions, starting with AIME, CyberShield and CyberNAS. From then on, every app with a window releases for Linux and Windows together, on both x86-64 and ARM64.

### Carried over from Version 1.1

Version 1.1 is folded into Version 2.0. These planned 1.1 items move into the Version 2 list, minus anything listed above as leaving or moving.

**Bug fixes**

- pkcs11-eventmgr fails when no smartcard is set up. It should only start when smartcard hardware is present.
- The cyberdeck-steam-notice autostart shows as failed when Steam isn't installed.
- Make Chrome the default during the OS install.
- The theme daemon resets the wallpaper and theme about every 15 seconds.
- The sound test in System Settings fails with "No such driver". Add libcanberra-pulse to Lite and Full.
- AIME's taskbar icon turns into the generic Wayland "W" after her window opens. Add StartupWMClass to her launcher.
- AIME's voice is silent on Lite because pulseaudio-utils is missing. Add pulseaudio-utils to Lite and Full.
- Audio defaults to the S/PDIF (IEC958) output. On first login, prefer an output that is actually connected.
- Pressing Print Screen at the SDDM login screen locks up the laptop.
- Logging out of the desktop hard-locks the machine.
- The Nomad login-gate keygen failure on first boot goes away, because all Project Nomad items, including the login gate, are removed.

**Features**

- Rename "I came from Windows" to "Configure Cyberdeck OS Style", with Windows 10, Windows 11, Mac OS and Linux layouts, matching look-alike menus, and a "Don't show this again" checkbox.
- Pods (Podman container GUI), pre-installed, with podman and the user podman socket.
- Enroll (fingerprint enrollment GUI), only when a fingerprint reader is detected.
- WINE preinstalled, so Windows .exe files open with a double-click. The handler also suggests a Linux alternative when there is a good one.
- A browser chooser at first run.
- A Cyberdeck first-run Tour.
- An official one-click upgrade path, with a snapshot first.
- A published support window, following Debian 13 security and LTS dates.
- More desktop layouts (Mac, Chromebook, classic KDE) in the style picker.
- An "everything creative" bundle: Inkscape, Blender, Darktable, Ardour, Scribus, Shotcut and Pencil2D.
- A support channel on GitHub Discussions, linked in the Manual and on the blog.
- AppImage menu integration.
- Microsoft font substitutes, email and notes apps, and handheld and Wi-Fi 7 firmware.
- The planned AIME Mode boot entry and AIME-only Live ISO are covered by the Version 2 Live images, which carry AIME 3.0 with root.

Carried over but listed above: KDiskMark and QNVSM (move into AIME 3.0), and ClamUI (removed as a Cyberdeck OS item, because CyberShield covers it).

### Carried over from the Version 2.0 goals

- A polished, multi-screen "Install Extras" setup app, also used by the live installer and Welcome.
- One Android-style system tray panel for quick settings.
- KDE Discover rebranded as "Software".
