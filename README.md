# Cyberdeck OS 2.0.2

> **[💖 Help me keep this free - Sponsor Now →](https://github.com/sponsors/venuspcs)**

Cyberdeck OS is a free, open-source, security-first Linux desktop built on Debian 13 for cyberdecks, laptops, rugged tablets, desktop rigs, homestead computers, and Raspberry Pi 5. It boots and runs completely offline, carries an offline knowledge library, ships with **AIME — the offline AI super-agent**, and puts every tool you need in one place.

**Status: Cyberdeck OS 2.0.2 is out!** [Version 2.0.2](https://github.com/venuspcs/cyberdeck-os/releases/tag/v2.0.2) (`v2.0.2`) is available now in four editions: **AMD64 Full**, **AMD64 Lite**, **Raspberry Pi 5 ARM64**, and the **WSL2 Edition (Windows 10/11)**.

- **Project Website:** [veteranprepper.org/p/cyberdeck-os.html](https://www.veteranprepper.org/p/cyberdeck-os.html)
- **GitHub Pages & Signed APT Repo:** [venuspcs.github.io/cyberdeck-os/](https://venuspcs.github.io/cyberdeck-os/) ([apt/](https://venuspcs.github.io/cyberdeck-os/apt/))
- **GitHub Release (split parts + `SHA256SUMS`):** [Releases `v2.0.2`](https://github.com/venuspcs/cyberdeck-os/releases/tag/v2.0.2)
- **Internet Archive (single-file direct downloads):** [archive.org/details/cyberdeck-os-2.0](https://archive.org/details/cyberdeck-os-2.0)
- **Cyberdeck OS 2.0.2 Manual:** [Cyberdeck-OS-Manual.pdf](branding/image/Cyberdeck-OS-Manual.pdf)

## Watch: Cyberdeck OS 2 - Your Private Digital Fortress

[![Watch Cyberdeck OS 2: Your Private Digital Fortress on YouTube](https://img.youtube.com/vi/j5BixHKhTME/hqdefault.jpg)](https://youtu.be/j5BixHKhTME)

**[Watch the full Cyberdeck OS 2 walkthrough on YouTube](https://youtu.be/j5BixHKhTME)**: installation and first boot, Install Extras (81 apps), the Windows 11 theme with Light and Dark Mode, AIME (the offline AI super-agent), CyberShield and CyberNAS.

| Chapter | Time |
| --- | --- |
| Intro & Cyberdeck OS 2 Installation | [00:00](https://youtu.be/j5BixHKhTME) |
| First Boot & Install Extras (81 Apps) | [01:16](https://youtu.be/j5BixHKhTME?t=76) |
| Windows 11 Theme & Light/Dark Mode | [02:26](https://youtu.be/j5BixHKhTME?t=146) |
| Curated App Categories Tour | [03:19](https://youtu.be/j5BixHKhTME?t=199) |
| CyberShield 1.4.1 Security Suite | [04:21](https://youtu.be/j5BixHKhTME?t=261) |
| AIME - The Offline AI Super-Agent | [05:27](https://youtu.be/j5BixHKhTME?t=327) |
| CyberNAS - Home NAS & Media Server | [06:53](https://youtu.be/j5BixHKhTME?t=413) |
| Outro & Free Downloads (veteranprepper.org) | [07:58](https://youtu.be/j5BixHKhTME?t=478) |

---

## What's in Cyberdeck OS 2.0.2

- **AIME 3.5.0 — the offline AI super-agent** — local AI chat, coding, vision, offline ZIM library browsing, offline maps, local image generation, bots, Team, and linked machines (pre-installed on Full, Raspberry Pi 5, and WSL2, with live boot-straight-to-AIME mode; one-click install on Lite).
- **CyberShield 1.5.0** (AMD64 Full & WSL2; 1.4.1 on Raspberry Pi 5) — real-time security, firewall, and threat protection with Light and Dark theme support.
- **CyberNAS 1.1.0** — built-in NAS and home server management with Light and Dark themes.
- **Cyberdeck App Store 1.1.0** — built-in Design Playbook app store with the signed Cyberdeck catalog (including Cyberdeck Password Manager 1.0.0).
- **Cyberdeck Update Manager with Password Manager 1.0.0** — Control Panel > Updates (`cyberdeck-app-updater`) tracks, verifies (SHA-256), and installs/updates AIME, CyberShield, CyberNAS, and Cyberdeck Password Manager.
- **Cyberdeck Screen Saver** — built-in screen saver suite and System Settings launcher.
- **Install Extras** — curated app catalog with one-click **Install Everything**, live search, **Grok Bot Desktop**, **Google Chrome**, ham/SDR tools, media tools, and dozens of field-ready apps.
- **Pick My OS** — switch your desktop layout to Windows 10, Windows 11, macOS, or classic KDE Plasma in one click.
- **Cyberdeck OS Control Panel** — every setting, hardware toggle, backup, and tool in a single hub.
- **VM Manager** — spin up and manage virtual machines right from your desktop.
- **Windows (`.exe`) & Android (`.apk`) App Support** — built into the Full edition so you can bring your existing apps along.
- **Offline Library** — self-hosted offline knowledge server (Kiwix, Jellyfin, Meshtastic Web, and more) stored on your `/library` drive.
- **Field-Ready Desktop** — Night Vision (red-only screen filter), Sunlight high-contrast mode, Day/Night theme switching, offline GRUB installer, and the complete **Cyberdeck OS 2.0.2 Manual** (PDF, ODT, HTML) right on the desktop.
- **Signed APT Repository (`amd64` and `arm64`)** — pre-configured out of the box for incremental updates through Software / Discover.

Cyberdeck OS 2.0.2 includes AIME 3.5.0, CyberNAS 1.1.0, and Cyberdeck App Store 1.1.0 in the AMD64 Full, Raspberry Pi 5 ARM64, and WSL2 editions; AMD64 Lite includes Cyberdeck App Store 1.1.0 and keeps a smaller footprint without preinstalling AIME or CyberNAS.

---

## Choose Your Edition

| Edition | Architecture | Size | Best For |
| --- | --- | --- | --- |
| **AMD64 Full** | x86-64 PCs, laptops, rugged tablets, desktops | 11 GiB (`.iso`) | Ready-to-roll main desktop or fully loaded cyberdeck with AIME 3.5.0, ham/SDR tools, Windows & Android app support pre-installed |
| **AMD64 Lite** | x86-64 PCs, older laptops, quick tests | 2.9 GiB (`.iso`) | Smaller download — not stripped down; its **Install Extras** offers everything Full has |
| **Raspberry Pi 5 ARM64** | Raspberry Pi 5 (microSD / USB SSD) | 2.53 GiB (`.img.xz`) | Portable ARM64 cyberdeck and field-ready node with auto-expanding root partition and first-boot setup |
| **WSL2 Edition (Windows 10/11)** | Windows 10/11 PCs with WSL2 (x86-64) | 1.5 GiB (`.wsl`, single file) or ~173 KB Windows installer (`.exe`) | Run Cyberdeck OS 2.0 inside Windows with no USB stick, repartitioning, or dual boot — AIME 3.5.0, CyberShield 1.5.0, CyberNAS 1.1.0, Cyberdeck App Store 1.1.0, and the signed APT repo included |

---

## Download & Verify

Single-file direct downloads are hosted on the [Internet Archive (`cyberdeck-os-2.0`)](https://archive.org/details/cyberdeck-os-2.0). GitHub Releases limits individual files to 2 GiB, so each edition is also mirrored on [GitHub Release `v2.0.2`](https://github.com/venuspcs/cyberdeck-os/releases/tag/v2.0.2) in 1900 MiB parts alongside `SHA256SUMS`.

### Reassemble from GitHub Release Parts

#### AMD64 Full (8.90 GiB — 6 parts: `part-aa` through `part-af`)
**Linux / macOS:**
```sh
cat Cyberdeck-OS-2.0.2-full.iso.part-* > Cyberdeck-OS-2.0.2-full.iso
sha256sum -c --ignore-missing SHA256SUMS
```
**Windows (Command Prompt):**
```cmd
copy /b Cyberdeck-OS-2.0.2-full.iso.part-aa+Cyberdeck-OS-2.0.2-full.iso.part-ab+Cyberdeck-OS-2.0.2-full.iso.part-ac+Cyberdeck-OS-2.0.2-full.iso.part-ad+Cyberdeck-OS-2.0.2-full.iso.part-ae+Cyberdeck-OS-2.0.2-full.iso.part-af Cyberdeck-OS-2.0.2-full.iso
certutil -hashfile Cyberdeck-OS-2.0.2-full.iso SHA256
```

#### AMD64 Lite (2.40 GiB — 2 parts: `part-aa`, `part-ab`)
**Linux / macOS:**
```sh
cat Cyberdeck-OS-2.0.2-lite.iso.part-* > Cyberdeck-OS-2.0.2-lite.iso
sha256sum -c --ignore-missing SHA256SUMS
```
**Windows (Command Prompt):**
```cmd
copy /b Cyberdeck-OS-2.0.2-lite.iso.part-aa+Cyberdeck-OS-2.0.2-lite.iso.part-ab Cyberdeck-OS-2.0.2-lite.iso
certutil -hashfile Cyberdeck-OS-2.0.2-lite.iso SHA256
```

#### Raspberry Pi 5 ARM64 (2.53 GiB — 2 parts: `part-aa`, `part-ab`)
**Linux / macOS:**
```sh
cat Cyberdeck-OS-2.0.2-pi5-arm64.img.xz.part-* > Cyberdeck-OS-2.0.2-pi5-arm64.img.xz
sha256sum -c --ignore-missing SHA256SUMS
```
**Windows (Command Prompt):**
```cmd
copy /b Cyberdeck-OS-2.0.2-pi5-arm64.img.xz.part-aa+Cyberdeck-OS-2.0.2-pi5-arm64.img.xz.part-ab Cyberdeck-OS-2.0.2-pi5-arm64.img.xz
certutil -hashfile Cyberdeck-OS-2.0.2-pi5-arm64.img.xz SHA256
```

### SHA-256 Checksums
```
ca39b2c94a8b731c7e3cb92454fb06764d230ea58621ba7a3396f8bdd2df9dd8  Cyberdeck-OS-2.0.2-full.iso
9870608c52c898d35b7f7a1508af15bbaada4b7695b2df7f0516630e3730492e  Cyberdeck-OS-2.0.2-lite.iso
d5844200d7214838619e2c6f6e479a59bde9b6c08ef34dfc5a55462520c26a8b  Cyberdeck-OS-2.0.2-pi5-arm64.img.xz
128446d7f7931a8068986f1c4d201afb8ce1f2cf1f02db584328054bf291b4a8  Cyberdeck-OS-2.0.2-wsl-amd64.wsl
c873bc0508717b3a7fdc4c2c1e285ea576c09a741590403b77edf59d5655797e  Cyberdeck-OS-2.0.2-WSL2-Setup.exe
```

---

### WSL2 Edition (Windows 10/11) — Windows installer or single-file download

**New: one-click Windows installer.** [Cyberdeck-OS-2.0.2-WSL2-Setup.exe](https://github.com/venuspcs/cyberdeck-os/releases/download/v2.0.0/Cyberdeck-OS-2.0.2-WSL2-Setup.exe) (~173 KB, 176,949 bytes) installs Cyberdeck OS 2.0 WSL2 like any other Windows app: it downloads `Cyberdeck-OS-2.0.2-wsl-amd64.wsl`, verifies its pinned SHA-256 checksum, imports it into WSL2, and adds Start Menu shortcuts plus Add/Remove Programs uninstall support.

Verify the installer on Windows (PowerShell or Command Prompt):
```cmd
certutil -hashfile Cyberdeck-OS-2.0.2-WSL2-Setup.exe SHA256
```

**winget:** `winget install VeteranPrepper.CyberdeckOSWSL2` — submitted to [`microsoft/winget-pkgs`](https://github.com/microsoft/winget-pkgs/pull/510822) and pending Microsoft review; this command will work once [PR #510822](https://github.com/microsoft/winget-pkgs/pull/510822) merges.

**Direct `.wsl` image:**

The WSL2 image is under GitHub's 2 GiB limit, so it downloads as one file from GitHub: [Cyberdeck-OS-2.0.2-wsl-amd64.wsl](https://github.com/venuspcs/cyberdeck-os/releases/download/v2.0.0/Cyberdeck-OS-2.0.2-wsl-amd64.wsl) (1.4 GiB).

Verify it on Windows (PowerShell or Command Prompt):
```cmd
certutil -hashfile Cyberdeck-OS-2.0.2-wsl-amd64.wsl SHA256
```

## Flashing & Installing

### AMD64 (Full & Lite)
1. Flash `Cyberdeck-OS-2.0.2-full.iso` or `Cyberdeck-OS-2.0.2-lite.iso` to a USB drive (16 GB+ for Full, 4 GB+ for Lite) using [balenaEtcher](https://etcher.balena.io/) or Rufus (DD Image mode).
2. Boot from the USB drive (legacy BIOS, UEFI, and Secure Boot are supported).
3. Try the live desktop or launch **Install Cyberdeck OS** from the desktop to install to your internal drive.

### Raspberry Pi 5 (ARM64)
1. Flash `Cyberdeck-OS-2.0.2-pi5-arm64.img.xz` directly to a microSD card or USB SSD (32 GB+ recommended) using **Raspberry Pi Imager** (*Use custom* — flashes `.img.xz` directly with no manual decompression needed), or from Linux:
```sh
xzcat Cyberdeck-OS-2.0.2-pi5-arm64.img.xz | sudo dd of=/dev/sdX bs=4M status=progress conv=fsync
```
*(Replace `/dev/sdX` with your actual target drive.)*
2. Insert the media into your Raspberry Pi 5 and power on. First-boot setup creates your user account and automatically expands the root partition to fill the drive.

### WSL2 Edition (Windows 10/11)
**Option A — Windows installer (easiest):**
1. Download [Cyberdeck-OS-2.0.2-WSL2-Setup.exe](https://github.com/venuspcs/cyberdeck-os/releases/download/v2.0.0/Cyberdeck-OS-2.0.2-WSL2-Setup.exe) (~173 KB) and run it (or run it silently with `Cyberdeck-OS-2.0.2-WSL2-Setup.exe /S`).
2. Open **Cyberdeck OS 2.0 WSL2** from the Start Menu. On first launch it downloads the official WSL2 image, verifies its pinned SHA-256 checksum, and sets it up in WSL2; later launches open straight into Cyberdeck OS 2.0.
3. To remove it, use Windows Settings → Installed Apps → **Cyberdeck OS 2.0 WSL2**.

**Option B — winget:** `winget install VeteranPrepper.CyberdeckOSWSL2` (submitted to `microsoft/winget-pkgs` and pending review — available once [PR #510822](https://github.com/microsoft/winget-pkgs/pull/510822) merges).

**Option C — direct `.wsl` image:**
1. Download [Cyberdeck-OS-2.0.2-wsl-amd64.wsl](https://github.com/venuspcs/cyberdeck-os/releases/download/v2.0.0/Cyberdeck-OS-2.0.2-wsl-amd64.wsl) and verify its SHA-256 (see above).
2. Open PowerShell in the folder where you saved it and install it:
```powershell
wsl --install --from-file .\Cyberdeck-OS-2.0.2-wsl-amd64.wsl
```
   Or import it manually (Windows 10 and Windows 11):
```powershell
wsl --import Cyberdeck-OS-2.0 C:\WSL\Cyberdeck-OS-2.0 .\Cyberdeck-OS-2.0.2-wsl-amd64.wsl --version 2
wsl -d Cyberdeck-OS-2.0
```
3. On first launch, create your Linux username and password. Then run `cyberdeck-info` to see installed versions and quick-start tips.

*(If WSL isn't set up on your PC yet, run `wsl --install` once and reboot first.)*

---

## System Requirements

- **AMD64 Minimum:** 64-bit x86-64 CPU, 4 GB RAM, 64 GB storage (8 GB+ RAM and 128 GB+ storage recommended for local AI models and offline libraries).
- **Raspberry Pi 5:** Raspberry Pi 5 (4 GB or 8 GB RAM), 32 GB+ microSD card or USB NVMe/SSD.
- **WSL2 Edition:** Windows 10 (version 2004 or later) or Windows 11, x86-64, with WSL 2 enabled; 4 GB+ RAM recommended.

---

## Signed APT Repository

Cyberdeck OS 2.0 ships pre-configured with our signed APT repository for both `amd64` and `arm64`:

- **Repo URL:** [https://venuspcs.github.io/cyberdeck-os/apt/](https://venuspcs.github.io/cyberdeck-os/apt/)
- **Documentation:** [docs/apt-repo.md](docs/apt-repo.md)

Updates arrive automatically through KDE Discover / Software or `sudo apt update && sudo apt upgrade`.

The repository also carries **Cyberdeck Password Manager 1.0.0**, the free, offline password manager for Linux. It installs with `sudo apt update && sudo apt install cyberdeck-password-manager`, and it is also on the [Cyberdeck Password Manager releases page](https://github.com/venuspcs/cyberdeck-password-manager/releases/tag/v1.0.0) as Flatpak and `.deb` downloads for x86_64 and ARM64.

---

## Repository Layout

| Path | What it holds |
| --- | --- |
| [build/](build/README.md) | live-build configuration, split by architecture |
| [installer/](installer/README.md) | Calamares configuration |
| [firstboot/](firstboot/README.md) | Welcome app, offline library install, and `/library` drive setup |
| [dashboard/](dashboard/README.md) | Field Dashboard Plasma widget and device drivers |
| [packages/](packages/README.md) | Package lists for the image |
| [devices/](devices/README.md) | Per-device ARM images |
| [control-panel/](control-panel/README.md) | Cyberdeck Control Panel |
| [branding/](branding/README.md) | Daybreak and Nightwatch art, boot splash, login, logo, and Manual |
| [scripts/](scripts/README.md) | Maintainer scripts |
| [docs/](docs/README.md) | Spec, roadmap, overview, and guides |

## Earlier Releases

Previous versions including [Version 1.0 (`v1.0.0`)](https://github.com/venuspcs/cyberdeck-os/releases/tag/v1.0.0) and earlier release candidates remain archived on the [GitHub Releases](https://github.com/venuspcs/cyberdeck-os/releases) page.

## Contributing

Hardware reports, field feedback, and documentation improvements are always welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md). Security reports go through [SECURITY.md](SECURITY.md).

Issue templates:
- [Bug report](.github/ISSUE_TEMPLATE/bug_report.md)
- [Hardware report](.github/ISSUE_TEMPLATE/hardware_report.md)
- [Hardware test report form](.github/ISSUE_TEMPLATE/hardware_report.yml)
- [Feature request](.github/ISSUE_TEMPLATE/feature_request.md)

## Support

Built by Richard Colbert ([@VeteranPrepper](https://x.com/VeteranPrepper)). Free and open source forever — donations support the veterans sanctuary:
- **Website:** [veteranprepper.org](https://www.veteranprepper.org/)
- **Guides and Gadgets store:** [guides.veteranprepper.org](https://guides.veteranprepper.org)

## License

- Code, build configuration, and scripts: GNU General Public License v3. See [LICENSE](LICENSE).
- Project documentation, including this README, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, the Markdown under `.github/`, and [docs/](docs/README.md): Creative Commons Attribution 4.0 International. See [LICENSE-docs](LICENSE-docs).
