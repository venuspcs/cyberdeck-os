# Beta 2 plan

Beta 2 is the branch `cursor/beta2-e4c6`, taken from Beta 1 after that image's code was frozen. Beta 1's ISO build is left alone. Nothing here is merged, tagged, or released until the maintainer says so.

The gap list is the 28 Nov 2026 analysis. The installer password item is not in this plan. `installer/calamares/modules/users.conf` still has `minLength: -1` and `libpwquality` `minlen=0`. the maintainer tested the installer: Calamares itself requires a strong password of at least 6 characters. That config is left as it is.

## Milestone 1 — optional installs

Stop the boot timers that install Extras, Chrome, and the third-party repositories. The Welcome screen offers them as checkboxes. Gamer, Windows compatibility, and Android are Preview rows and do not install anything.

## Milestone 2 — Welcome and Control Panel

Replace the placeholder with the real first-run pages: optional installs, updates, privacy and security, backup, and touch calibration. The Control Panel uses the same pages after the first run.

## Milestone 3 — NVIDIA and Secure Boot signing

A driver that builds on kernel 7.3, and a guided MOK enrollment instead of telling people to turn Secure Boot off. Correct the README and SPEC claims.

## Milestone 4 — updates

Unattended upgrades cover the backports kernel, Mesa, and firmware, plus only the third-party repositories the user opted into. A graphical updater. The updates guide matches that.

## Milestone 5 — snapshots and encryption

A separate `@home` subvolume, kept out of system snapshots, with a retention policy. This has to ship in Beta 2. Verify the rollback guide. Test the LUKS checkbox end to end and label it for laptops. Fix Install alongside, including the GRUB prompt hang and os-prober so Windows is on the boot menu.

## Milestone 6 — hardware basics

SOF sound firmware, Broadcom Wi-Fi, Bluetooth, fwupd, CUPS and driverless printing, SANE scanning, and zram swap. Other should-have hardware items from the analysis that fit Beta 2.

## Milestone 7 — release notes and docs

The release workflow stops titling every tag Alpha 3. Checksums can be signed. A hardware compatibility list template. Fix the doc contradictions: VirtualBox and Secure Boot, "nothing extra" versus a general-purpose desktop, 256 GB versus the installer's lower limit, and the stale roadmap. The roadmap records Beta 2, RC1, and 1.0.

## Milestone 8 — novice desktop

Ask Cyberdeck AI, offline, with a desktop icon on the live and installed systems. The Cyberdeck Security Center. Touchpad off while a mouse is connected. On-screen keyboard when there is a touchscreen and no physical keyboard. Touch calibration on the live boot and the installed first boot. balenaEtcher in Utilities, and Dolphin actions to mount, unmount, and flash an ISO or IMG.

## Preview, not a promise

Waydroid and any other item that can slip past the Beta 2 window is labeled Preview and does not install by default.
