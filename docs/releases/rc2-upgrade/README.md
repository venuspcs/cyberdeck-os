# Cyberdeck OS RC1.2 -> RC2 in-place upgrade

One script: `rc2-inplace.sh`. Its sha256 is in `rc2-inplace.sh.sha256`.
**Real hardware: UNTESTED.** It has been checked in CI and with `--dry-run` only. Report results on GitHub issues.

## Run it

    sha256sum -c rc2-inplace.sh.sha256        # must print: rc2-inplace.sh: OK
    bash rc2-inplace.sh --dry-run             # preview for this machine, changes nothing
    sudo bash rc2-inplace.sh                  # the upgrade (needs the network)

The script is safe to run again. It never reboots. Log out and back in afterwards so the menu shows the new apps.
Its log is `/var/log/cyberdeck-rc2-upgrade.log`. Originals of replaced files go to `/var/backups/cyberdeck-rc2/`.

There is one option: `--no-nomad` skips the Project Nomad / shared Ollama step.

## What it does

1. It checks that this is Cyberdeck OS rc1.2 (Debian 13, amd64). On RC1/RC1.1 it stops and tells you to run rc1.2-inplace.sh first.
2. It relabels the system rc2.
3. It installs the RC2 files:
   - Install Extras with the new apps;
   - the Control Panel and "I came from Windows";
   - Convert to MP4;
   - the Steam notice;
   - the home-folder owner fix;
   - the shared Ollama bridge;
   - Nomad auto-install;
   - the NVIDIA Container Toolkit helper;
   - the Navigate menu;
   - the RC2 manual.
4. It installs `openjdk-25-jdk okular cheese ffmpeg libreoffice-writer libreoffice-calc libreoffice-impress libreoffice-plasma libreoffice-kf6 python3-pyqt6` plus VS Code (`code`, from Microsoft's repository). Then it removes the duplicate `/usr/local/share/applications/code.desktop`.
5. If Ghidra is installed, it starts with Java 25.
6. It gives root-owned `~/.local/share/applications` (and other desktop folders) back to their owner.
7. If Project Nomad is set up:
   - Nomad switches to the host Ollama, and the `nomad_ollama` container is stopped.
   - Every Nomad app except Vaultwarden is installed.
   - On an NVIDIA machine with Docker, the NVIDIA Container Toolkit is installed.

8. It refreshes the app menu: `update-desktop-database`, then `kbuildsycoca6 --noincremental` as each desktop user, so new entries such as Ghidra show up without logging out.

The fixed NVIDIA Flatpak GL helper is installed in step 3, before apt runs. It now runs flatpak as the desktop user's name, not `#1000`, and it skips the extension when that is already installed.

It does not touch the kernel, GRUB, partitions, LUKS or your files.
