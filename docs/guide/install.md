# Installing

**Status: written for Beta 3 (Scythe).**

Download the ISO from GitHub Releases. Join the parts if the release split the file, check SHA256, then write the USB. Secure Boot can stay on. The full walk-through is [docs/INSTALL.md](../INSTALL.md).

On the live desktop, open **Install Cyberdeck OS**. The installer first asks how to encrypt the disk. Erase disk replaces the disk with GPT, an EFI system partition, a small unencrypted `/boot`, and a Btrfs root. When encryption is on, the root is LUKS2. Install alongside needs a GPT disk with free space. Manual partitioning is the advanced path. Calamares asks for the account password. See [Disk encryption](encryption.md).

The boot menu title is Cyberdeck OS Beta 3 (Scythe). It lists the 7.3 backports kernel, the Debian 13 6.12 kernel, and a Safe graphics line (nomodeset, Plasma on X11). An NVIDIA card boots the 6.12 kernel, which is the one the packaged driver builds against. The finish screen says to remove the USB drive, then restart.

This guide is licensed under [CC BY 4.0](../../LICENSE-docs).
