# Changelog

Notes for published images and work toward the next one.

## Version 1.0

Private build. Not published. Real hardware: UNTESTED until confirmed on the maintainer's machines.

- Version strings: every user-visible label now says Version 1.0 (`VERSION_ID=1.0`, os-release, lsb-release, issue, motd, About This System, Calamares, GRUB and live boot menu titles, Plymouth, live SDDM banner, manual). The old release-candidate and beta labels and the Homestead codename are gone from the image. Older entries below stay as history.
- Both editions: Google Chrome is the default browser. Brave stays installed as the fallback. Chrome downloads about 2 minutes after the first online boot, so live sessions open links in Brave until then.
- Install Extras: the preset row is now "Install All Suggested Apps" (it still shows the full list before installing).
- Installer slideshow: circuit splash with the Cyberdeck OS logo.
- Installed systems no longer get the old Beta 2 banner in `/etc/issue`, `/etc/issue.net` and `/etc/motd` from `cyberdeck-installed-fix`; they say Version 1.0.
- Manual: the chapter "What's new in Release Candidate 2" is now "What's new in Version 1.0"; PDF and ODT regenerated.
- ISO files from the 1.0 build script are named `Cyberdeck-OS-1.0-full.iso` and `Cyberdeck-OS-1.0-lite.iso`, with the volume labels `CYBERDECK_OS_1_0_FULL` and `CYBERDECK_OS_1_0_LITE`.

## Release Candidate 2 (v0.7.0-rc2), Homestead

Public AMD64 pre-release (Full and Lite). Built and checked in CI. Real hardware: UNTESTED.

- Version strings: Release Candidate 2 (`rc2`, tag `v0.7.0-rc2`).
- **Both editions:** `openjdk-25-jdk` (Ghidra 12.2; Ghidra's launcher sets `JAVA_HOME` to Java 25, and Install Extras no longer installs openjdk-21), `okular`, `cheese`, `ffmpeg`, LibreOffice Writer/Calc/Impress with `libreoffice-plasma` (and `libreoffice-kf6` on Lite), `python3-pyqt6`, and VS Code as the `code` package from Microsoft's repository (installed by `cyberdeck-apply-image --packages` for both profiles; the build fails if it is missing). The duplicate `/usr/local/share/applications/code.desktop` is removed.
- **Cyberdeck OS Control Panel** (`control-panel/cyberdeck-control-panel`, PyQt6, touch-sized tiles, cyan #00cff0 / orange #f39a1e): Display, Network, Sound, Power, Updates, Install Extras, I came from Windows, AIME, Artex, Project Nomad, Nomad Setup, Backups, Manual. Shown in the menu (Settings).
- **I came from Windows** (`cyberdeck-windows-picker`): Windows 10 / 11 style panel layouts with backup and Undo, and a Windows-app to Linux-app map with Open / Get it (Install Extras). First run once after the first login on an installed system; always in the menu.
- **Convert to MP4** Dolphin service menu (`/usr/share/kio/servicemenus/cyberdeck-convert-to-mp4.desktop`, `cyberdeck-convert-mp4`): libx264 CRF 23 preset fast, yuv420p, AAC 128k, `+faststart`; `ffmpeg -n` and a free-name rule so it never overwrites; kdialog / notify-send popup when done.
- **Install Extras:** 31 new rows and a `recipe` method (`/usr/lib/cyberdeck/extras-recipes.sh`) for pinned downloads and pipx/Docker apps. Development: Android Studio, GitHub Desktop + gh, Copilot for VS Code, ESPHome (pipx), esptool-js (web shortcut), ESP-Flasher (Jason2866, v4.8.1 pinned). Games: Waydroid. Office: GnuCash, KMyMoney, HomeBank, Money Manager Ex, Firefly III (Docker, 127.0.0.1:8095). Math: Qalculate, KCalc, Octave, gnuplot, R, PSPP. Navigate: GPXSee, QGroundControl, GPSBabel, Seeker (thewhiteh4t/seeker, pinned commit, port 8097). Utilities: qFlipper, K3b. Multimedia: K3b. Radio: SDR++, Gqrx, SDRconnect, GNU Radio, SigDigger (v0.3.0 pinned), QSpectrumAnalyzer.
- KDE menu: Education is renamed Navigate (`kf5-education.directory` override and an applications-merged menu); qFlipper is listed under Utilities only.
- **Project Nomad:** setup always uses one host Ollama (127.0.0.1:11434) shared by Artex, AIME and Nomad; containers reach it through `cyberdeck-ollama-bridge.socket` on the Docker bridge gateway, so there is no 11434 clash. `cyberdeck-nomad-autoinstall` points Nomad at the host Ollama and installs every Nomad service except Vaultwarden. `cyberdeck-nvidia-container-toolkit` (fingerprint-checked NVIDIA repo) runs on Full with an NVIDIA GPU and from Nomad setup.
- **Steam:** one-time first-launch notice (`cyberdeck-steam-notice`, autostart).
- **Home folders:** `cyberdeck-home-perms` (boot service, end of every Install Extras run, and the upgrade) gives root-owned `~/.local/share/applications` and other desktop folders back to their owner; it never follows symlinks. Windows-launcher folders are created with the user as owner.
- Manual: new chapter "What's new in Release Candidate 2"; PDF regenerated and attached to the release.
- In-place upgrade RC1.2 -> RC2: `scripts/build-upgrade-rc2.sh <dir>` builds `rc2-inplace.sh` (relabel, RC2 files, packages, VS Code, Ghidra Java 25, home-folder fix, Nomad shared Ollama and auto-install, NVIDIA Container Toolkit). No kernel or boot loader changes. Checked with `--dry-run` only.
- Fixes from the first real RC1.2 -> RC2 upgrade (the Rig, Full, NVIDIA):
  - The NVIDIA Flatpak GL helper passed `#1000` to runuser ("user #1000 does not exist"). It now resolves the user name from getent, then SUDO_USER, then uid 1000, and skips cleanly when the extension is already installed. The upgrade ships the fixed helper before its apt step, because the apt hook runs it.
  - The Ghidra menu entry did not appear until `kbuildsycoca6 --noincremental` was run. The new `cyberdeck-menu-refresh` runs update-desktop-database and kbuildsycoca6 as each desktop user. It runs at the end of the upgrade and of every Install Extras run, and the image build runs update-desktop-database after it adds desktop files.
- **Night-vision mode (2.1 item 1, private Rig test first).** `cyberdeck-nightvision on|off|toggle|status|level [1-5]|up|down [--dry-run]` runs as the desktop user. Turning it on saves the current Night Light keys (kwinrc `NightColor`), colour scheme and per-display brightness (`org.kde.ScreenBrightness`), then applies a strength level:

  | Level | Night Light | Brightness (share of yours) | Colour scheme |
  |---|---|---|---|
  | 1 | 3400 K | 100 % | yours (light tint) |
  | 2 | 2700 K | 85 % | yours |
  | 3 (default) | 2000 K | 65 % | Cyberdeck Night Vision |
  | 4 | 1500 K | 45 % | Cyberdeck Night Vision |
  | 5 | 1000 K | 25 % | Cyberdeck Night Vision (full tactical) |

  The last level is kept in `~/.config/cyberdeck/nightvision.conf`; changing it while on applies live, always relative to the saved originals. Off restores exactly what was saved. The first Rig test (fixed 1000 K, 20 %) was too dark and red to read on a TV, so the levels were added and the `CyberdeckNightVision` scheme was redone: body text is a bright salmon red on near-black, at least 7:1 contrast (the self-test checks it).

  Controls: a Control Panel tile with an on/off button and a 1-5 slider; a tray moon (`cyberdeck-nightvision-tray`, autostart) that speaks StatusNotifierItem + dbusmenu over D-Bus (python3-dbus, python3-gi; falls back to a plain Qt tray icon without the wheel). Click the moon to toggle. Scroll over it for one level per notch, where off counts as level 0: up from off turns it on at level 1, and down from level 1 turns it off. Right-click gives On/Off, levels 1-5 with the current one checked, Stronger/Weaker and the Control Panel tile. The tooltip shows the level. Shortcuts: Meta+Shift+N toggles, Meta+Shift+PgUp is stronger and Meta+Shift+PgDown is weaker (desktop-file actions; Plasma 6 `[services][cyberdeck-nightvision.desktop]` in kglobalshortcutsrc). `scripts/build-nightvision-test.sh` builds `rc2-nightvision-test.sh`, a user-only installer for the Rig test with `--dry-run` and `--undo`. It upgrades cleanly over an earlier test copy: it turns night vision off with the old copy first, which restores the original settings. Real hardware: UNTESTED.
- CI: `scripts/check-rc2.sh` (source wiring, package lists, catalog rows, upgrade checksum and the new self-tests).

## 2.1: Waydroid, GPSBabel window, SDRplay (private, local rc2; status: pending the Rig check)

- **Rig test fixes (after the first rc2-abc-test.sh run on the Rig):**
  - Waydroid: the binder check no longer depends on `modprobe` being on the user's PATH (it lives in /usr/sbin). It also accepts the binder_linux module file for the running kernel (any compression) and `CONFIG_ANDROID_BINDER_IPC=y|m` in /boot/config-$(uname -r). The pkexec install step loads binder_linux and writes `/etc/modules-load.d/cyberdeck-binder.conf`; the image and the upgrade ship that file.
  - Control Panel: programs are looked up as given, on PATH, then in known user test folders (`~/.local/share/cyberdeck-nv-test/bin`, `~/.local/share/cyberdeck-abc-test/bin`, `~/.local/bin`), so the Night vision tile finds the night-vision test copy.
  - GPSBabel tile: when GPSBabel is missing the tile says "GPSBabel (tap to install)", asks, installs gpsbabel-gui with pkexec and then opens GPSBabel's window.
  - SDRplay: Debian's SoapySDR.pc has no `modulesdir`, so the module folder came out empty and the status said "SoapySDRPlay3: not installed" although `/usr/lib/x86_64-linux-gnu/SoapySDR/modules0.8/libsdrPlaySupport.so` was there (installed on the Rig at 15:41 CT). The folder now falls back to SoapySDR's default. The setup logs to `/var/log/cyberdeck-sdrplay-setup.log` and keeps build logs in `/var/lib/cyberdeck/sdrplay-build/`, and explains a SoapySDRPlay3 failure in plain words. The SDRplay entry asks whether to install SDR++ in the same step (`--with-sdrpp` / `--no-sdrpp`).
  - Install Extras: the divider rows were a line of dashes, which kdialog reads as an option ("Unknown options: ----"), so the window never opened. The divider is now a line of box-drawing characters and the items follow `--`. A kdialog error is shown instead of a silent exit. Self-test with a fake kdialog that rejects leading "-".
  - GnuCash is ticked by default in Install Extras (the "I came from Windows" window offers it as the Quicken replacement).
  - "Everything in Full" in Install Extras: the preset row stood for only the "Full-edition" category of the catalog, so the apps in the other categories (Development, Office, Math, Navigate, Multimedia, Radio) were never picked, while Artex and GnuCash were ticked by default. It now stands for every app in the Install Extras window (all categories) except Project Nomad, and apps already installed are removed before anything is installed. Artex and GnuCash are not ticked by default when they are already installed. The Install Extras window resolves the preset itself, so the Rig test copy works even with the older system installer. Read-only check: `cyberdeck-extras-gui --preset-selection` (or `cyberdeck-extras-install --dry-run everything-in-full`, which a normal user may run and which only prints "Would install: ...").
  - Install Extras confirmation for presets: kdialog cannot tick the other rows when "Everything in Full" is ticked, so it looked as if only the default-ticked app was chosen. The preset row now reads "★ Everything in Full (shows the full list before installing)". When a preset is ticked and OK is pressed, a second window lists every app that will be installed by name, with the count, and offers Install or Back. Back returns to the checklist with the same ticks. Nothing installs before Install.


- **Waydroid (Android apps).** Upstream Waydroid from Debian 13 backports (no third-party repo). Thin helper `cyberdeck-waydroid` (`/usr/bin`): checks Wayland and the kernel's binder driver first, with plain messages; offers to install Waydroid from backports (pkexec) if missing; then runs Waydroid's own `waydroid first-launch` (Waydroid's setup window downloads Android, about 1 GB). Control Panel tile "Android apps (Waydroid)" (Software). Hidden `cyberdeck-waydroid.desktop` (NoDisplay) so it doesn't duplicate upstream Waydroid's own entry. Install Extras "waydroid" row is now a recipe that uses backports.
- **GPSBabel window.** GPSBabel's own Qt window: Debian `gpsbabel-gui` (provides `gpsbabelfe` and `gpsbabel.desktop`). Install Extras "gpsbabel" row now installs `gpsbabel-gui`. `gpsbabel.desktop` added to the Navigate menu. Control Panel tile "GPSBabel" (Cyberdeck tools).
- **SDRplay.** Official SDRplay API 3.15.2 installer (pinned sha256) plus upstream SoapySDRPlay3 0.5.3 (pinned sha256), with SDR++. `/usr/sbin/cyberdeck-sdrplay-setup` unpacks SDRplay's own installer (not run interactively) and puts its files in SDRplay's default places, including SDRplay's udev rules and service; builds SoapySDRPlay3. The SDRplay licence is shown and must be accepted by the person (reads from the terminal; with no terminal it stops without installing). User entry `/usr/bin/cyberdeck-sdrplay` (menu "SDRplay", Control Panel tile "SDRplay") shows the status in plain words (including "no SDRplay device found"), then 1) install/repair 2) open SDR++ 3) close. Install Extras "sdrplay" row adds SDR++ and the SDRplay entry only; it does not accept the licence.
- Device support provided by the official SDRplay API/SoapySDRPlay3 driver (no hardware on hand during testing).
- Private Rig test: `scripts/build-abc-test.sh <dir>` -> `rc2-abc-test.sh` (+ .sha256), user-only test copy with its own Control Panel entry; does not touch the night-vision test copy.

## Release Candidate 1.2 (v0.7.0-rc1.2), Homestead

Private AMD64 test build (Full and Lite). Not published. Built and checked in CI only; not tested on real hardware.

Found by installing RC1.1 on the Cyberdeck (Lite) and The_Rig (Full): the base OS installed, but none of the extras picked in the Calamares installer were installed.

- **The Extras / optional-packages pages are removed from the Calamares installer, on Lite and Full.** Removed: the `packagechooser` pages (Artex and Nomad, Gamer, AI Tools, Toolkit, Windows, Phone Link, Ham, Utilities, Creative, Presets), their `packagechooser*.conf` files and `instances:` entries, the `cyberdeckextras` job and module, the `cyberdeck-installer-extras apply` line in `shellprocess.conf`, and `firstboot/cyberdeck-installer-extras`. The rest of the installer flow is unchanged (`shellprocess@apt` stays).
- Extras install only from the desktop **Install Extras** app. Install Extras itself is not changed. It never read the installer step: its catalog, loader, installer and GUI do not use any Calamares file.
- CI: `scripts/check-calamares-no-extras.sh` fails the build (source tree and the built image's `/etc/calamares`) if an extras page, module or job comes back. `check-calamares-extras-path.sh` and the Extras-page checks are removed. Install Extras self-test lines that read the removed page configs are removed.
- Version strings: Release Candidate 1.2 (`rc1.2`, tag `v0.7.0-rc1.2`).
- **Hardware check (new, `cyberdeck-hwcheck`).** Runs as a Calamares post-install step (`shellprocess@hwcheck`, after `sources-final` and `shellprocess@apt`), at first boot if it had no network, and from the in-place upgrade (same code). No installer questions. It reads lspci (GPU vendors: NVIDIA, AMD, Intel, hybrid), CPU vendor, laptop or desktop, Wi-Fi and Bluetooth chips and touchscreen, then: picks the kernel (Debian 13 backports 7.3.x as default; NVIDIA Turing-or-newer also gets 7.3 because the 595 open DKMS driver built against 7.3 in the `NVIDIA kernel feasibility` workflow, but only if every installed DKMS module builds on 7.3 on that machine, otherwise 7.3 is removed again; NVIDIA older than Turing and unknown hardware stay on 6.12); installs the NVIDIA driver when an NVIDIA GPU is present and a `prime-run` helper on NVIDIA+AMD/Intel machines; installs `amd64-microcode` or `intel-microcode` and only the Wi-Fi/GPU firmware the detected chips need; keeps 6.12 LTS as the GRUB fallback and removes kernels that match neither. Detection failure or no network never blocks the install (6.12, generic drivers, retry at first boot). Every decision is logged to `/var/log/cyberdeck-hwcheck.log`. The live ISO still ships and boots only 6.12. Real hardware not tested.
- CI: `scripts/check-hwcheck.sh` mocks lspci for NVIDIA, AMD-only, Intel-only, hybrid, old NVIDIA, unknown and empty machines and checks the kernel and packages; the built-image check requires the tool and only 6.12 modules in the live image.
- **Install Extras fixes** (found in the RC1.1 hardware logs): a stale `file:/run/live/medium` apt source is removed before apt runs (it made `apt-get update` exit 100 and stopped the `set -e` Node.js and Ghidra installers); the first-boot service and the GUI installer take a lock and wait for apt (and apt waits 10 min for the dpkg lock); `/usr/share/man/man1..8` always exist (openjdk-21 postinst on Lite); `desktop-file-utils` is in the base (balena-etcher postinst on Lite); "already installed" (AIME flatpak) counts as success; the NVIDIA Flatpak GL and Windows-launcher shortcut side steps are warnings; `gpg --dearmor` no longer fails on the second Node.js run; the Node.js tools install for the first normal user when there is no desktop session (the first-boot pending run died with "Refusing to install dsh and REA as root"); stderr of a failed extra is now captured in the log (it used to be lost: `out=$(...) 2>&1` redirected the assignment, not the command, which is why the log said only "details in ..."); and after apt work the installer runs `dpkg --configure -a` and `apt-get -f install`.
- In-place upgrade RC1.1 -> RC1.2: `scripts/build-upgrade.sh <dir>` builds one self-contained `rc1.2-inplace.sh` (relabel, fixed Install Extras files, the one-time apt/dpkg repair, the hardware check, and a re-run of failed or pending extras). Tested in a QEMU VM only.
- Fixes from the first real upgrades (Rig = Full, Cyberdeck = Lite):
  - Secure Boot key enrollment never blocks an unattended run (no `mokutil --import` outside a visible terminal); the upgrade asks last, on the tty.
  - Install Extras is single-instance (flock); `ack=yes` / `artex=yes` from `installer-extras.conf` are honored on Lite and Full.
  - Lite base image has Chrome (timer enabled), Grok Bot and conky-all; the upgrade installs them if missing.
  - Extras Flatpaks install system-wide only and are skipped if present in either scope; the upgrade removes duplicate `--user` copies.
  - AIME install picks the highest `aime-v*` release by version and installs `--system` only.
  - Artex: `ARTEX_BIND_ADDR=127.0.0.1`, Docker-first start script, Docker Engine + compose + buildx and Ollama installed by the extra, service waits for Docker and Ollama and restarts on failure.
  - Lite parity: Install Extras on Lite offers everything Full preinstalls or offers (group "Full-edition", "Everything in Full"); `scripts/check-lite-parity.sh` enforces it.
- **Conky HUD on Lite.** RC1.1 Lite shipped the HUD scripts (`cyberdeck-conky-session`, the autostart entry, and Settings > Conky HUD On/Off) but not the `conky-all` package, so the journal showed `exec: /usr/bin/conky: not found` and the toggle still printed "Conky HUD on". `conky-all` is now in the Lite (and ci) package lists; Full already had it from `alpha3.list.chroot`. The session and toggle scripts show a desktop notification if the binary is still missing, and the toggle only prints "on" after a conky process starts. The built-image check requires `/usr/bin/conky` on both editions. The in-place upgrade installs `conky-all` if it is missing, and updates the two scripts.
- CI: `scripts/check-apt-repair.sh`, and `scripts/check-extras-chroot.sh` runs the real extras installer in a chroot of the built image, started with the live-medium source and no man1.

## Release Candidate 1 (v0.7.0-rc1), Homestead

Private AMD64 test build (Full and Lite). Not published. Built and checked in CI only; not tested on real hardware. ARM64 and Raspberry Pi images are deferred until AMD64 reaches Version 1.0.0.

Rebrands the image to Release Candidate 1 (os-release, lsb-release, GRUB, Plymouth, SDDM/Calamares, KDE About, issue/motd, boot menu). Folds in the changes agreed after Beta 3.2:

- Windows-style shortcuts (Ctrl+F1-F4 freed so Ctrl+F4 closes tabs; Ctrl+Shift+Esc, Ctrl+Alt+Del, Meta+R/S/I) on new builds only.
- Conky shows CPU and GPU temperature, GPU usage and VRAM.
- AIME is no longer preinstalled. It is an Install Extras option that downloads and verifies the newest published AIME release.
- New Cyberdeck Toolkit Install Extras option (repair, hardware-testing and security tools), not preinstalled.
- Install Extras bug fixes from the Cyberdeck (Beta 3.2): per-user installs now resolve the desktop user name (the old `runuser -u "#1000"` failed for Steam, Heroic, Lutris, Bottles, Cartridges, itch, Windows launchers, Wine/Bottles, CHIRP-next and balenaEtcher); `cyberdeck-secureboot-sign` creates `/etc/dkms/sign-kernel-objects.d` before writing its config; and Artex, the Node.js tools and Ghidra now retry network downloads with a timeout and a clear retry-later message.

Other agreed AMD64 roadmap items are tracked in the RC1 README and the open RC1 pull requests.

Not in RC1 (planned for later): the Cyberdeck Field Dashboard (now a separate add-on delivered through Discover, including its BLE battery/solar drivers), the Control Panel finish, night-vision/sunlight display modes, encryption tiers, extra themes/sounds/splash, the came-from-Windows layout picker, and CI pinning (#35).

## Beta 3.2 (v0.6.2-beta3.2)

Published as the pre-release [v0.6.2-beta3.2](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.2-beta3.2) on 5 December 2026 (America/Chicago). It is a Lite and a Full AMD64 image. Bug fixes from a clean install of Beta 3.1 on an ASUS Vivobook S16 on 5 December 2026 are listed below, and the optional installer pages from the installer-options work shipped in this image. It has been built and checked in CI only and has not been tested on real hardware. [Beta 3.1](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.1-beta3.1) stays available as the previous pre-release.

1. The Calamares extras module is installed under `/usr/lib/calamares/modules`, which is a path Calamares searches. The build fails if it is not.
2. The installer asks for a network before it opens. Offline, a dialog offers Wi-Fi settings, Retry, or Install offline. The extras module still loads with no network and skips downloads.
3. The Artex installer no longer overwrites its install directory while writing `.env`, so the service and menu entry are created. The extras log includes the command's own error text.
4. Choosing Project Nomad in the installer runs the Nomad install on first boot and logs success or failure. Open WebUI is part of that stack and stays on 127.0.0.1. A finished install replaces the Setup icon with menu and desktop launchers for Project Nomad, Open WebUI, and Artex. The Setup icon stays if the install does not finish.
5. The AIME desktop icon runs the installed Flatpak. It opens the download page only when the Flatpak is not installed.
6. The full image ships the newest published AIME release (the `aime-v*` tag marked Latest) and checks its sha256.
7. A oneshot creates the Nomad gate session key before the auth service. Both gate services require that unit and start after it. The key stays mode 600.
8. ufw allows AIME's peer ports 8766/tcp and 8767/udp from private networks only (10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16).
9. New installs check for software updates automatically, every day, and apply system updates immediately. The defaults are in `/etc/xdg/PlasmaDiscoverUpdates` and `/etc/xdg/discoverrc`.
10. After install, the live-medium apt source is removed and Debian is listed once, in `debian.sources`.
11. The ISO EFI boot uses Debian's signed shim and signed GRUB, plus `EFI/debian/grub.cfg` that finds the ISO. A QEMU boot with Microsoft keys enrolled fails if the firmware reports an invalid signature. This is not a hardware result.
12. The release workflow names Lite and Full from the artifact path, so Lite no longer overwrites Full. A rerun does not rename the release to a private-test draft.

### Installer options

These shipped in the published Beta 3.2 images. Not tested on real hardware. Do not treat the new installer pages as confirmed.

- Installer pages for Gamer (Steam with steam-devices, Heroic, Lutris, Bottles, Cartridges, itch, Windows game launchers through Lutris), AI Tools (Node.js), Windows apps (Bottles), Phone Link (KDE Connect), Ham (CHIRP-next, replacing Debian CHIRP in Full), Utilities (balenaEtcher 2.1.9, sha256-pinned, with Dolphin mount and flash actions), Creative / Media, and Minimal or Max Everything presets. Nothing is preselected. Epic, WinApps, and the Windows 11 look-alike are listed as planned and cannot be selected.
- The choices are queued in `/var/lib/cyberdeck/extras-pending` and install on first boot with a network, never inside the installer. Flatpak is installed first when a Flatpak app is chosen on Lite.
- When an NVIDIA GPU is present and a game app is chosen, the matching Flatpak GL and GL32 NVIDIA extensions are installed, and checked again after apt runs (skipped offline, time-capped).
- Install Extras shows category, size, and description, and lists apps waiting for a network.
- Full installs LibreOffice's Plasma controls (`libreoffice-kf6`). Offered on 5 December and not yet confirmed.
- The default sound theme is Oxygen.
- The touchpad turns off while a mouse is connected. On a touchscreen with no keyboard the on-screen keyboard turns on. Touchscreens are found through udev, and a finished calibration is saved and re-applied at login.
- The KDE Connect ports (1714-1764, private ranges only) open only when Phone Link is installed.
- Optional circuit-background GRUB and login-screen variants are installed beside the defaults.
- [REVIEW] A live boot entry "Live (nouveau, Secure Boot)". `cyberdeck-gpu` uses nouveau for that entry, and also when Secure Boot is on and the proprietary NVIDIA module does not load. 6.12 stays the default kernel.
- A CI job builds NVIDIA modules against the trixie-backports 7.x kernel. That job passed for this release. It does not change the ISO, and it is not a hardware result.
- [REVIEW] `docs/ENCRYPTION-PLAN.md` is a design for encryption tiers. Nothing is built.

## Beta 3.1 (v0.6.1-beta3.1)

Published as the pre-release [v0.6.1-beta3.1](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.1-beta3.1) on 5 December 2026 (America/Chicago). It is a Lite and a Full AMD64 image. It has been tested in QEMU only and has not been booted on real hardware. [Beta 3 (Scythe)](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.0-beta3) stays available as the previous stable beta.


### One Conky HUD at login

The HUD window is a normal window, so KDE's session manager saved it at logout and opened it again at the next login, on top of the HUD started by the autostart entry. On the Rig that saved session listed both `~/.config/cyberdeck/conky.conf` and `/etc/cyberdeck/conky.conf`. Adding `conky` to `[General] excludeApps` in `ksmserverrc` left a single HUD. That setting is the system KDE default at `/etc/xdg/ksmserverrc`, installed with the Conky autostart files. Existing entries in `excludeApps` stay (`cyberdeck-conky-session` and `spectacle`).

The session file is copied into the image with the Conky autostart files. Discover does not deliver it. An in-place machine gets it by running `cyberdeck-apply-image` again. A new install gets it from `cyberdeck-installed-fix`. An account's `~/.config/ksmserverrc` overrides `/etc/xdg/ksmserverrc` and keeps the extra HUD until that file is replaced. Both scripts replace it for each account under `/home`.

The Conky switch starts `/usr/bin/cyberdeck-conky-session`, the same program the autostart entry runs. The static `/etc/cyberdeck/conky.conf` is no longer installed.

### Image notes

The image installs `cyberdeck-archive-keyring` (version 2026.12.05, including the apt pin). It does not write `cyberdeck.sources` itself. Publishing 2026.12.05 to the live apt repository needs the signing key.

`cyberdeck-theme` changes only the lock-screen wallpaper keys. A lock timeout set by the user stays put.

Also in this image, and untested on hardware: Maliit in the session, Qt Virtual Keyboard on the login screen, a 15-second shutdown timeout with 90 seconds for Docker and containerd, memtest86+, lm-sensors, auto-rotate when a touchscreen and accelerometer are present, button and tablet tools, and the microcontroller tools listed in [docs/BETA3.1.md](docs/BETA3.1.md). Nomad is not `compose stop`ped at shutdown. That would mark its `unless-stopped` containers, so Nomad, Open WebUI, and the Nomad Ollama would stay down after reboot. dockerd stops them. Arduino IDE 2, arduino-cli, PlatformIO, and ufbt are upstream builds installed during the image build. Flipper One's released host tool in Debian is `rockusb`. The on-device Flipper OS installer is not embedded.

## Beta 3 (Scythe)

Published as the pre-release [v0.6.0-beta3](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.0-beta3), with a Full and a Lite ISO.

### Calamares bootloader

A test ISO failed at the graphical installer bootloader step because `installer/calamares/modules/bootloader.conf` set `grubInstall: true` (Calamares ran the command `True`) and omitted required command keys. After that file was corrected in the live session, a fresh UEFI Calamares install on a Getac F110 G5 (NVMe) completed and booted on 2 December 2026. That verified configuration is in the published v0.6.0-beta3 ISO. Do not treat a published ISO as hardware-verified until that exact image is installed on the same hardware.

### Hardware

- Getac F110 G5: fresh Calamares install, 2 December 2026, after the live-session bootloader correction. Capacitive touchscreen. Public ISO not posted at the time of the test.
- In-place upgrades from Beta 2 (no wipe) booted the same day on an Asus Vivobook S16 and on an AMD64 desktop with an RTX 3060 Ti. The desktop ran Plasma Wayland on kernel 6.12 with the NVIDIA 550 driver. Those upgrades used a maintainer script, not a GitHub Release package.

Still unconfirmed on hardware: 1440p and 4K scaling and refresh, a LUKS install on a real NVMe drive, and Meshtastic with a radio attached.

### Also in the test branch

- Debian logos, themes, and the login banner are replaced with Cyberdeck OS.
- The full image can ship AIME 1.0.6 from the `aime-1.0.6` workflow. Lite keeps the download shortcut. AIME does not get root or sudo.
- Kate is the default text editor. Conky reads the product name and the live network devices. World Monitor is in the menu.
- Optional Artex, under Install Extras / Security, binds to loopback and uses only local Ollama.
- An open NVIDIA 595 driver is in the test-image notes. There is no hardware result for 595. NVIDIA systems in these tests stayed on the 6.12 kernel and the 550 driver. A 7.3 kernel DKMS attempt was deferred.

AIME 1.0.7 notes are in `packages/aime/CHANGELOG.md`. AIME is not part of the Cyberdeck OS image. The last public AIME release is 1.0.2. 1.0.7 is the next one, and it is a draft until it is published.

## Beta 1 (Plow)

### Automatic multi-WAN load balancing

When two or more internet connections are up at once, such as wired Ethernet plus Wi-Fi or a USB tether, Cyberdeck OS spreads new outbound connections across the healthy ones. Each link keeps its own gateway. A link that cannot reach the internet is left out of the route, and a link that drops is removed so later connections fail over. One healthy link uses ordinary routing. A VPN that takes the default route is left in charge.

This is per-flow ECMP, not single-stream bonding. The kernel hashes each connection, including its ports, so two downloads can use two links. One download is not split across links.

It is on by default. `cyberdeck-multiwan status` shows the links. Set `ENABLED=no` in `/etc/cyberdeck/multiwan.conf`, or run `sudo cyberdeck-multiwan off`, to turn it off.

### Remote Nomad asks for your login

The Nomad admin page on this computer, http://127.0.0.1:8080, stays open with no password. From another computer on the local network, use https:// this computer's LAN address, port 8443. Accept the certificate once. The login is a Cyberdeck account in the sudo or cyberdeck-admin group. The public internet is blocked, including over IPv6.

Open WebUI is https://127.0.0.1:3443 here and on port 3443 from the LAN. It uses that same login. The proxy tells WebUI who signed in, and throws away any copy of that header sent by the browser. The first administrator to open it becomes the WebUI admin. The account created at install is not in the docker group, so Docker asks for the administrator password.

### Meshtastic web server

`meshtasticd` listens for Meshtastic Web on https://localhost:9443. Accept the self-signed certificate once. The TCP API on port 4403, and port 9443, are open to localhost and the local network only.
