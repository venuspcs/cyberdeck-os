# installer/

Calamares configuration and the non-interactive install path used to test the disk layout.

The live desktop icon **Install Cyberdeck OS** is the Debian Calamares launcher with that name. It opens Calamares. Erase disk uses GPT, a 512 MiB EFI system partition on UEFI machines, a 1 MiB BIOS boot partition, and one Btrfs root. Alongside and manual partitioning stay available. Optional encryption is Calamares' own LUKS checkbox. Snapper is configured at the end of the install, and apt takes a snapshot before later package changes.

`cyberdeck-autoinstall` performs the same GPT, ESP, BIOS-boot, and Btrfs layout without the GUI so a virtual machine can install the live squashfs and reboot it. It is the test path. The desktop path is Calamares.

Calamares stops the install below 3.5 GiB of RAM or 55 GiB of disk. That is a machine sold as 4 GB of RAM and 64 GB of disk: a 64 GB drive is about 60 GiB and still passes, and a 32 GB disk does not. 8 GB of RAM and a 128 GB SSD are the everyday minimum, and 16 GB with a 256 GB NVMe SSD is the recommendation. See [docs/HARDWARE.md](../docs/HARDWARE.md).

Requirements: [docs/SPEC.md](../docs/SPEC.md), sections 6 and 7.
