# Cyberdeck OS Release Candidate 2 (Homestead)
RC2 is a public pre-release for AMD64, in Full and Lite.

**Real hardware: UNTESTED.** These ISOs were built and checked in CI. Some parts were tried in a virtual machine only (listed below). Nothing in RC2 has been confirmed on a real machine yet, including boot, the installer, graphics, NVIDIA, touch, sound, SDR radios, Waydroid and the GPU in Docker. Please report what works and what does not on GitHub issues.

## What's new

- **Cyberdeck OS Control Panel.** One touch-friendly place for Display, Network, Sound, Power, Updates, Install Extras, Artex, AIME, Project Nomad, Backups and the manual.
- **I came from Windows.** Pick a Windows 10 or 11 style taskbar (with Undo), and see which Linux app replaces each Windows app you know. It opens once after the first login on an installed system, and is in the menu any time.
- **Convert to MP4** in Dolphin. Right-click videos, and it makes an H.264/AAC MP4 next to the original. It never overwrites a file and pops up when it's done.
- **In both editions:** Java 25 (Ghidra 12.2 runs again), Okular, Cheese, ffmpeg, LibreOffice Writer, Calc and Impress, and VS Code as the real `code` package. The duplicate VS Code menu entry is gone.
- **Install Extras adds 31 apps:**
  - Development: Android Studio, GitHub Desktop + gh, GitHub Copilot for VS Code, ESPHome, ESP Web Tools (esptool-js), ESP-Flasher.
  - Games: Waydroid.
  - Office: GnuCash, KMyMoney, HomeBank, Money Manager Ex, Firefly III (Docker, this computer only).
  - Math: Qalculate, KCalc, Octave, gnuplot, R, PSPP.
  - Navigate (the app menu's Education is now Navigate): GPXSee, QGroundControl, GPSBabel, Seeker.
  - Utilities: qFlipper, K3b. Multimedia: K3b.
  - Radio (new): SDR++, Gqrx, SDRconnect, GNU Radio, SigDigger, QSpectrumAnalyzer.
- **Project Nomad** setup installs every Nomad app except Vaultwarden. Artex, AIME and Nomad share one Ollama, so there is no port 11434 clash. Full with an NVIDIA card gets the NVIDIA Container Toolkit.
- **Steam** shows a one-time notice on its first launch, so the long silent self-update doesn't look like a hang.
- **Fixes:** installers can no longer leave `~/.local/share/applications` owned by root, and it is repaired at boot if they did. New menu entries (for example Ghidra) show up right away. The NVIDIA Flatpak GL step runs as the real desktop user, and it skips the extension when that is already installed.
- **Manual:** updated for RC2 (new "What's new in Release Candidate 2" chapter). It's attached here as Cyberdeck-OS-Manual-RC2.pdf.

## Tested how

- **CI:** both ISOs built, plus every source check and self-test.
- **VM only:** see the release report. These results do not cover real hardware.
- **Untested:** everything on real hardware.

## Known issues

- GPSBabel is a command-line tool, so it has no menu entry.
- SDRplay RSP radios need SDRplay's own API driver, which is not included.
- SDRconnect downloads from an unversioned SDRplay link pinned to one checksum. When SDRplay updates it, the install stops and points you to their download page.
- Waydroid needs a Wayland session and `sudo waydroid init` once.

## Get it

**Already on RC1.2?**
1. Download rc2-inplace.sh, rc2-inplace.sh.sha256 and rc2-upgrade-README.md.
2. Run `sha256sum -c rc2-inplace.sh.sha256`.
3. Preview the changes with `bash rc2-inplace.sh --dry-run`.
4. Run `sudo bash rc2-inplace.sh`. It doesn't change the kernel or boot loader and never reboots.

On RC1.1, run rc1.2-inplace.sh from v0.7.0-rc1.2 first.

**Fresh install?**
1. Download every .part- file for your edition, plus SHA256SUMS.
2. Join the parts: `cat cyberdeck-os-amd64-full.hybrid.iso.part-* > cyberdeck-os-amd64-full.hybrid.iso` (use lite for Lite).
3. Run `sha256sum -c --ignore-missing SHA256SUMS`. Every line should say OK.

Learn more: https://github.com/venuspcs/cyberdeck-os/blob/v0.7.0-rc2/CHANGELOG.md
