# Cyberdeck OS RC1.1 -> RC1.2 in-place upgrade

One script: `rc1.2-inplace.sh` (its sha256 is in `rc1.2-inplace.sh.sha256`).
Public pre-release. The RC1.2 fixes were applied by hand on two real machines and worked: a Full desktop (kernel 7.3, NVIDIA 595) and a Lite AMD laptop (kernel 7.3). This combined script was smoke-tested in a QEMU VM.

## Run it

    sha256sum -c rc1.2-inplace.sh.sha256        # must print: rc1.2-inplace.sh: OK
    bash rc1.2-inplace.sh --dry-run             # preview for this machine, changes nothing
    sudo bash rc1.2-inplace.sh                  # the upgrade (needs the network)
    sudo reboot                                 # only if it says a new kernel was installed

Safe to run again. Log: `/var/log/cyberdeck-rc1.2-upgrade.log`. The hardware decisions are logged to `/var/log/cyberdeck-hwcheck.log`.

Options:
- `--no-kernel`: do everything except the kernel change.
- `--no-mok`: do not ask about the Secure Boot key at the end (see step 10).
- `--rollback`: boot the 6.12 entry first, then run this. It removes the 7.x kernel and puts back the 6.12 metapackages.

## What it does

1. It checks that this is Cyberdeck OS rc1/rc1.1 (Debian 13, amd64). Otherwise it stops.
2. It relabels the system rc1.2. The original files are kept in `/var/backups/cyberdeck-rc1.2/`.
3. It installs the fixed Install Extras scripts and list, the new `cyberdeck-hwcheck`, the Conky HUD scripts, the Artex start script and service, the Chrome units and the Secure Boot helper.
4. One-time repair:
   - remove the stale `file:/run/live/medium` apt source;
   - create `/usr/share/man/man1..8`;
   - make apt wait up to 10 minutes for the dpkg lock;
   - install `desktop-file-utils`;
   - install `conky-all` if `/usr/bin/conky` is missing (Lite RC1.1 shipped the HUD without the package);
   - run `dpkg --configure -a` and `apt-get -f install`.
5. Hardware check, the same tool new installs run. It installs microcode, the needed firmware, and the NVIDIA driver plus `prime-run` where there's an NVIDIA GPU. Then it picks the kernel:
   - The Debian 13 backports kernel 7.3.x is the default.
   - 6.12 stays as the GRUB fallback.
   - Every DKMS module you have now (NVIDIA, VirtualBox...) must build on 7.3, or the 7.3 kernel is removed again.
6. It re-installs the extras that failed on RC1.1 (from `extras-pending` or the extras log) and clears `extras-pending` when they're all in.
   - Your installer answers in `/etc/cyberdeck/installer-extras.conf` are honored on Lite and Full: `ack=yes` (the testing warning) counts as `--i-acknowledge`, and `artex=yes` puts Artex in the list. (RC1.1 Lite skipped this and Artex failed.)
   - An installed AIME is refreshed to the newest published release (RC1.1 installed 1.0.9 although 1.0.10 existed).
   - Only one Install Extras can run at a time (a lock); a second one waits, then stops without changing anything.
7. Artex repair, only if Artex is installed: fixes `ARTEX_BIND_ADDR` in `/opt/artex/.env` (it must be `127.0.0.1`, not `127.0.0.1:8787`), installs the new start script and service (Docker first, Podman only if Docker is absent), installs Docker Engine + the compose plugin + buildx and Ollama if missing, and restarts Artex in the background. The first start builds the images and takes a while: `journalctl -fu cyberdeck-artex`.
8. It removes the `--user` copy of an extras Flatpak when the system copy exists (RC1.1 installed many twice). Settings and saves are kept. From now on extras Flatpaks are system-wide only.
9. Base apps: it enables and starts the Chrome timer (Lite RC1.1 never turned it on), installs Chrome and Grok Bot if they're missing, and fixes the Grok Bot sandbox permission. Once Grok Bot is installed you can delete the AppImage copy.
10. Secure Boot key: only if you installed VirtualBox/NVIDIA module signing and Secure Boot is on. This is the one question of the whole upgrade, it comes last, and it is written to the terminal (not to the log pipe, where the prompt used to be invisible and the upgrade hung for an hour). Type a one-time password twice, restart, and on the blue screen choose **Enroll MOK > Continue > Yes > password > Reboot**. If you skip it nothing breaks: VirtualBox's driver just stays off. Finish any time with `sudo cyberdeck-secureboot-sign --enroll` (or the menu entry "Set up VirtualBox for Secure Boot"). Install Extras never asks; it prints a reminder at the end.

Install Extras now also lists **every app Full has** (group "Full-edition", and "Everything in Full" at the top between two divider lines). The upgrade only makes them available; it installs none of them. On Full they show as "[already installed]". Project Nomad is in the list but is not part of "Everything in Full".

It does not touch partitions, LUKS, your files, shim or the GRUB packages, and it never reboots.
