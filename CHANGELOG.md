## Version 2.0.2 (v2.0.2) — 2026-12-29

All four editions (**AMD64 Full**, **AMD64 Lite**, **Raspberry Pi 5 ARM64**, and **WSL2 Edition**) plus the signed APT repository (`cyberdeck-archive-keyring 2026.12.29` for `amd64` and `arm64`).

- **Cyberdeck App Store 1.1.0** preinstalled with the signed Cyberdeck catalog (including Cyberdeck Password Manager 1.0.0).
- **Cyberdeck Password Manager 1.0.0 in Update Manager**: `cyberdeck-app-updater` and Control Panel > Updates now check, verify (SHA-256), and install/update Cyberdeck Password Manager alongside AIME, CyberShield, and CyberNAS.
- **Updated Bundled Apps**: AIME 3.5.0 (Full, Pi 5, WSL2; clean `--system` Flatpak upgrade removes stale `--user` duplicates), CyberShield 1.5.0 (AMD64 Full & WSL2; 1.4.1 on Pi 5), CyberNAS 1.1.0 (Full, Pi 5, WSL2). Lite continues to preinstall neither AIME nor CyberNAS.
- **Bug Fixes**: restores `/usr/sbin/cyberdeck-lan-firewall` so Docker starts on Full; adds `cyberdeck-extras-install`, ARM64 recipes, and Debian `pkexec` on Raspberry Pi 5; waits for APT/dpkg locks at first boot; prevents duplicate native Chrome beside Flatpak `com.google.Chrome`, keeps user default browser, grants home/`/media` access, and fixes KDE taskbar pins; points AIME links at `venuspcs/aime` latest.
- **Why It's Free UI**: replaces Donate/Contribute elements in OS apps with a short sentence and small bottom-right "Why it's free" button linking `https://www.veteranprepper.org/p/why-its-free.html`.

## AIME 3.0.0 (2026-12-14)

Public AIME 3.0: offline chat and coding, Library with full ZIM browsing, linked computers (x86_64 + ARM64), offline maps, local images, bots and Team. Flatpaks: AIME-3.0.0-x86_64.flatpak and AIME-3.0.0-aarch64.flatpak.

# Changelog

Notes for published images and work toward the next one.

## Version 1.0 (v1.0.0)

Published 8 December 2026 for AMD64, Full and Lite. No codename. Both ISOs were built on the maintainer's machine from tag `v1.0.0`. Full is installed and running on the maintainer's desktop (RTX 3060 Ti); other hardware is untested.

- Every user-visible label says Version 1.0 (os-release `VERSION_ID=1.0`, About This System, Calamares, GRUB and live boot menus, Plymouth, SDDM, issue and motd, manual).
- Google Chrome is the default browser on both editions; Brave stays installed as the fallback.
- Circuit theme on GRUB, Plymouth, the live boot menu, SDDM, the lock screen and the installer slideshow.
- Built in since Release Candidate 1.2: the Cyberdeck OS Control Panel, the "I came from Windows" picker, Convert to MP4, adjustable night-vision mode (levels 1-5, tray moon, Control Panel slider), the Waydroid, GPSBabel and SDRplay helpers, Java 25 for Ghidra, and VS Code.
- Install Extras: the preset row is "Install All Suggested Apps" (it shows the full list first), AIME installs per user and is offered as an update when a newer release is out, and downloads during the ISO build retry on network resets.
- Audio: the Lite ISO adds `pulseaudio-utils` and `libcanberra-pulse` (AIME voice and the KDE sound test). Full does not have them yet: `sudo apt install pulseaudio-utils libcanberra-pulse`. Some desktops default to the S/PDIF output; pick HDMI or headphones in Sound settings. Version 1.1 will pick a connected output.
- Files: `Cyberdeck-OS-1.0-full.iso` (7,779,889,152 bytes, four parts) and `Cyberdeck-OS-1.0-lite.iso` (2,715,615,232 bytes, two parts).
  - Full SHA256: `f7d9accd8b8d9cfa2d3764729ebe24ba18a61fbcb2bb85e698438beefddf06c0`
  - Lite SHA256: `a25b022d92dd502048276f1450da048e74bbb948b1a5a979a22819ae14e7390f`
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

AIME 1.0.7 notes are in `packages/aime/CHANGELOG.md`. AIME is not part of the Cyberdeck OS image. The latest published AIME release is [aime-v2.0.3](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v2.0.3).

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