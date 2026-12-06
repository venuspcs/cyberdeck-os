# Disk encryption tiers

**Status: design only. Needs the maintainer's go-ahead. Not built.**

This is a [REVIEW] note for boot and encryption. It does not change the installer. TPM auto-unlock is not implemented.

## What the installer does today

Calamares offers its own LUKS checkbox. It is off unless the person installing turns it on (`preCheckEncryption: false` in `installer/calamares/modules/partition.conf`). The generation is LUKS2. Erase-disk keeps the 1 MiB BIOS boot partition and `/boot` unencrypted so GRUB can start. The root filesystem can be encrypted.

The install sequence includes the `luksbootkeyfile` module. That stores a key file the initramfs can use after the passphrase has been entered once. It does not create a second key, and it does not show one on screen.

The partition module has no setting that generates a recovery key, displays it, or asks the user to save it. `docs/INSTALL.md` still says that losing the passphrase means there is no recovery.

The comment in `partition.conf` mentions a passphrase, a recovery key, or TPM2. Only the passphrase path exists. Docs that say TPM unlock is later are still accurate.

## What the maintainer asked for (28 Nov 2026)

LUKS2, with the most secure tier that the machine can use preselected:

1. TPM2 auto-unlock when Secure Boot is on.
2. A passphrase when a TPM is present and Secure Boot is off.
3. A passphrase when there is no TPM.
4. Always show a recovery key.
5. The user can override the preselected tier.

## Proposed design, not implemented

Do this only after the maintainer approves it. It changes what the machine trusts at boot.

- Keep LUKS2. Keep `/boot` and the BIOS boot partition unencrypted.
- After the root partition is opened with the passphrase the user chose, enroll a recovery key with `systemd-cryptenroll --recovery-key`. Show that key once in the installer, and tell the user to write it down. The installer does not store a copy.
- TPM2 auto-unlock, only when Secure Boot is on and the user kept that tier: `systemd-cryptenroll --tpm2-device=auto` with a PCR set the maintainer still has to choose. A likely set is PCR 7 (Secure Boot state) plus PCR 11 or the UKI/initrd measurement the image actually extends. Do not enroll PCR 0-4 blindly. A firmware update would lock the user out if those PCRs are required and no recovery key works.
- When Secure Boot is off, or there is no TPM, do not enroll a TPM key. The passphrase and the recovery key are the only unlock methods.
- The preselected tier can be changed in the partition step before the disk is written.
- The recovery key is shown even when TPM unlock is selected.
- No shared signing key, no sudoers rule, and no change to the live session.

## Hardware check, after it is built

Not tested, and not testable from this design note:

- Rig, Secure Boot off: passphrase unlock, recovery key shown, TPM not enrolled.
- A Secure Boot machine: TPM unlocks after the first passphrase boot, and the recovery key still opens the disk if the TPM measurement changes.
- A machine with no TPM: passphrase only, recovery key shown.

This document is licensed under [CC BY 4.0](../LICENSE-docs).
