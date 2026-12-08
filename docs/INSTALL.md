# Install Cyberdeck OS

Cyberdeck OS is a Debian 13 live system for 64-bit PCs (AMD64). The image file is one hybrid ISO, `cyberdeck-os-amd64-lite.hybrid.iso`. It boots on UEFI and on legacy BIOS, and it can install to a disk with Calamares. The desktop icon is **Install Cyberdeck OS**.

**Cyberdeck OS V1 (Coming 12/8/2026).** Until then, the latest public download is Release Candidate 1.2 (Homestead), the previous release candidate, pre-release tag [`v0.7.0-rc1.2`](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.7.0-rc1.2). It has two images, **Full** (about 7.2 GB joined) and **Lite** (about 2.1 GB joined). [Beta 3.2](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.2-beta3.2) stays available as the previous pre-release. [Beta 3 (Scythe)](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.0-beta3) stays available as the previous stable beta. Beta 1 (Plow) stays at `v0.4.0-beta1` and Alpha 3 (Hatchet) at `v0.3.0-alpha3`. The commands below use the Lite file names. For Full, replace `lite` with `full`. Full has four parts (`part-aa` to `part-ad`). Lite for RC1.2 has two (`part-aa` and `part-ab`).

GitHub Release files are limited to 2 GB, so both images are split. Full is `cyberdeck-os-amd64-full.hybrid.iso.part-aa` to `part-ad`. Lite is `cyberdeck-os-amd64-lite.hybrid.iso.part-aa` and `part-ab`. `SHA256SUMS` covers each part and both joined ISOs. The joined Lite ISO hash is `1176300f80a3cb62cfc92c86efc628709040b60e53d49006766211c2dc99a381`. The joined Full ISO hash is `fac9ad4eda20107f71cdafc4324f57bc1d398328ee2a6c9eb64f6ad2e378c491`. Check the parts you downloaded, then join them, then run `sha256sum -c --ignore-missing SHA256SUMS`.

Use a USB drive of **16 GB or larger** for Full, and **4 GB or larger** for Lite. Writing the USB erases that drive.

Tested it? [Tell us how it went](https://github.com/venuspcs/cyberdeck-os/issues/new?template=hardware_report.yml).

Apple Silicon Macs (M1 and later) cannot boot this image. An ARM64 image is planned and is not this download.

## Contents

1. [Download and check the checksum](#1-download-and-check-the-checksum)
2. [Unzip the download](#2-unzip-the-download)
3. [Make a bootable USB](#3-make-a-bootable-usb)
4. [Boot the computer](#4-boot-the-computer)
5. [Live session and installer](#5-live-session-and-installer)
6. [Troubleshooting](#6-troubleshooting)
7. [NVIDIA driver on an installed system](#7-nvidia-driver-on-an-installed-system)

## 1. Download and check the checksum

You need the ISO and a file named `SHA256SUMS`. Unzip the download first (section 2). `SHA256SUMS` is inside that zip, next to the ISO. The checksum file is one line: the SHA256 hash, two spaces, then `cyberdeck-os-amd64-lite.hybrid.iso`.

Check the hash before you write the USB. If it does not match, download again. Do not flash a file that failed the check.

### GitHub Releases

Open [the Releases page](https://github.com/venuspcs/cyberdeck-os/releases).

Alpha 3 is published there as a pre-release, tag `v0.3.0-alpha3`. Download every `part-*` file and `SHA256SUMS`. The build writes `cyberdeck-os-amd64-lite.hybrid.iso`; the release splits that file because GitHub allows 2 GB per asset.

Join the parts before you check the ISO hash or write the USB.

Linux:

```sh
cat cyberdeck-os-amd64-lite.hybrid.iso.part-* > cyberdeck-os-amd64-lite.hybrid.iso
sha256sum -c --ignore-missing SHA256SUMS
```

Windows Command Prompt, in the folder that contains the parts:

```bat
copy /b cyberdeck-os-amd64-lite.hybrid.iso.part-aa+cyberdeck-os-amd64-lite.hybrid.iso.part-ab cyberdeck-os-amd64-lite.hybrid.iso
```

Add further `+part-ac` names if the release has more than two parts. Then compare `Get-FileHash` with the ISO line in `SHA256SUMS`. Also check each part's own line in `SHA256SUMS` before joining if a download was interrupted.

### What you can download today

The image is a GitHub Actions artifact. Artifacts are kept for **7 days**, then deleted. If the download is missing, open a newer successful run.

1. Open [Build AMD64 ISO](https://github.com/venuspcs/cyberdeck-os/actions/workflows/build-amd64.yml).
2. Open the newest run that finished successfully.
3. Download the artifact named `cyberdeck-os-amd64-full`.

GitHub saves that download as a zip, `cyberdeck-os-amd64-full.zip`. Inside it are:

- `cyberdeck-os-amd64-lite.hybrid.iso`
- `SHA256SUMS`

Those two files may sit in a folder (often `build/amd64`) inside the zip. Use the files with those names.

A second artifact, `cyberdeck-os-amd64-ci`, is a smaller test image. Use `cyberdeck-os-amd64-full` unless you were told to use the test image.

The ISO is a single file. The only archive around it is that artifact zip.

### Windows (PowerShell)

Extract the zip first (see below), then open PowerShell in the folder that contains both files. The hash must match the first field in `SHA256SUMS`. Letter case does not matter.

```powershell
Get-FileHash -Algorithm SHA256 .\cyberdeck-os-amd64-lite.hybrid.iso
Get-Content .\SHA256SUMS
```

Or let PowerShell compare them:

```powershell
$expected = (Get-Content -Raw .\SHA256SUMS).Trim().Split(" ", [System.StringSplitOptions]::RemoveEmptyEntries)[0].ToLower()
$actual = (Get-FileHash -Algorithm SHA256 .\cyberdeck-os-amd64-lite.hybrid.iso).Hash.ToLower()
if ($actual -eq $expected) { "MATCH" } else { "NOT A MATCH" }
```

`MATCH` means the file is intact.

### macOS

In Terminal, `cd` to the folder that contains both files, then:

```sh
shasum -a 256 -c SHA256SUMS
```

You want a line ending in `OK`. To print the hash yourself:

```sh
shasum -a 256 cyberdeck-os-amd64-lite.hybrid.iso
```

Compare that hash with the hash in `SHA256SUMS`.

### Linux

In the folder that contains both files:

```sh
sha256sum -c --ignore-missing SHA256SUMS
```

A good file prints:

```text
cyberdeck-os-amd64-lite.hybrid.iso: OK
```

## 2. Unzip the download

The Actions download is a normal zip of one ISO plus `SHA256SUMS`. Unzip it, then check the checksum. Do not point the USB writer at the zip.

### Windows

- File Explorer: right-click `cyberdeck-os-amd64-full.zip`, choose **Extract All**, and pick a folder.
- 7-Zip: right-click the zip, then **7-Zip** → **Extract Here** (or **Extract to `cyberdeck-os-amd64-full\`**).

### macOS

Double-click the zip. Finder unpacks it next to the zip.

### Linux

```sh
unzip cyberdeck-os-amd64-full.zip
```

If `unzip` is not installed, `7z x cyberdeck-os-amd64-full.zip` does the same job.

### Split parts

Current builds ship as one ISO inside the zip. Join files only when the download page lists several parts of that same image.

If a later `` `<version>` `` release is split, that page lists the real part names. Download every part into one folder and join them in the order the page lists. The placeholders below are not real filenames.

Windows Command Prompt, with the parts in one folder:

```bat
copy /b <first-part>+<second-part>+<third-part> cyberdeck-os-amd64-lite.hybrid.iso
```

7-Zip on Windows, macOS, or Linux: put every part in the same folder, right-click the **first** part, and extract. Or:

```sh
7z x <first-part>
```

Linux and macOS can also concatenate parts that were split as raw pieces:

```sh
cat <first-part> <second-part> <third-part> > cyberdeck-os-amd64-lite.hybrid.iso
```

Then check `SHA256SUMS` against the joined ISO before you write the USB.

## 3. Make a bootable USB

**This erases the whole USB drive.** Copy off anything you still need. Unplug other USB disks so you do not pick the wrong one. Dragging the ISO onto a normal USB does not make it boot, except on Ventoy after Ventoy itself is installed.

Use the `.hybrid.iso` file, after the checksum matches.

### Rufus (Windows)

1. Download Rufus from [rufus.ie](https://rufus.ie/) and start it.
2. **Device:** your USB drive.
3. **Boot selection:** `cyberdeck-os-amd64-lite.hybrid.iso`.
4. When Rufus asks how to write the image, choose **DD Image mode**.
5. In DD Image mode, Rufus copies the hybrid image unchanged. The **Partition scheme** box does not change the result. That image already boots UEFI and legacy BIOS.
6. If you stay in **ISO Image mode** instead, the partition scheme does matter: **GPT** for UEFI, **MBR** for legacy BIOS/CSM. Prefer DD Image mode for this ISO.
7. Click **Start** and confirm the erase warning.

### balenaEtcher (Windows, macOS, Linux)

1. Download Etcher from [etcher.balena.io](https://etcher.balena.io/).
2. Click **Flash from file** and choose the `.hybrid.iso` (not the zip).
3. Click **Select target** and choose the USB drive. Check the size.
4. Click **Flash**. Etcher warns you that the drive will be erased.

### Ventoy (more than one ISO on one USB)

1. Download Ventoy from [ventoy.net](https://www.ventoy.net/).
2. Install Ventoy onto the USB. That step erases the drive. Install the UEFI option, the BIOS option, or both, to match the computers you boot.
3. When the install finishes, copy `cyberdeck-os-amd64-lite.hybrid.iso` onto the large Ventoy data partition, like any other file. You can copy other ISOs beside it.
4. Boot the USB and pick Cyberdeck OS from the Ventoy menu.

### Linux `dd`

1. Plug in the USB and list disks:

   ```sh
   lsblk -o NAME,SIZE,TYPE,MODEL,TRAN,MOUNTPOINT
   ```

2. Find the row whose `TRAN` is `usb` and whose size matches the stick. The name is something like `sdb`. Your internal disk is often `sda` or `nvme0n1`, and it has your system mounted on it. **Do not use that disk.**
3. Unmount any partitions of the USB, not the internal disk. If the stick is `sdb`:

   ```sh
   udisksctl unmount -b /dev/sdb1
   ```

   Repeat for `sdb2` and so on if they are mounted. `umount` is fine if `udisksctl` is missing.
4. Write the whole disk (`sdb`), not a partition (`sdb1`). Replace `sdX` with the name you read from `lsblk`:

   ```sh
   sudo dd if=cyberdeck-os-amd64-lite.hybrid.iso of=/dev/sdX bs=4M status=progress conv=fsync
   sudo sync
   ```

5. Wait until `dd` and `sync` both return. Then unplug the USB.

### macOS `dd`

1. List disks:

   ```sh
   diskutil list
   ```

2. Find the **external, physical** disk whose size matches the USB stick. It looks like `/dev/disk2`. The internal drive is usually `/dev/disk0`. **Do not use the internal drive.**
3. Unmount the USB (the whole disk, not one slice). Replace `N` with the number from `diskutil list`:

   ```sh
   diskutil unmountDisk /dev/diskN
   ```

4. Write to the raw device `rdiskN` (faster than `diskN`):

   ```sh
   sudo dd if=cyberdeck-os-amd64-lite.hybrid.iso of=/dev/rdiskN bs=4m
   ```

5. When `dd` finishes:

   ```sh
   diskutil eject /dev/diskN
   ```

## 4. Boot the computer

Plug the USB in, then power on. Open the one-time boot menu and choose the USB. It may show up as the brand of the stick, as `CYBERDECKOS`, or as UEFI: the stick name.

Tap the key as soon as the logo appears. Tap it again if the computer boots the internal disk. Keys differ by model. The table is the one-time **boot menu**. Firmware setup is a different screen, usually Del, F2, or F10 (HP).

| Vendor | Common boot-menu key |
| --- | --- |
| Asus | Esc |
| Acer | F12 (turn on **F12 Boot Menu** in firmware setup first) |
| Dell | F12 |
| HP | Esc, then F9 |
| Lenovo | F12. Some IdeaPads use Fn+F12, or a small Novo button |
| MSI | F11 |
| Gigabyte | F12 |
| ASRock | F11 |
| Toshiba | F12 (some models need the F12 menu enabled in setup) |
| Samsung | F10 or Esc |
| Apple, Intel Mac | Option (Alt). Choose **EFI Boot** |

### UEFI

Prefer UEFI when the menu lists both a UEFI USB entry and a legacy USB entry. The ISO's UEFI bootloader is GRUB.

### Legacy BIOS / CSM

The same ISO also has a legacy BIOS bootloader (syslinux). Use it when the computer has no UEFI, or when the UEFI entry will not start.

If the USB is missing, open firmware setup and enable CSM or Legacy support. Many PCs hide the legacy entry until CSM is on. Some firmware will not enable CSM and Secure Boot at the same time. Use the UEFI entry when Secure Boot is on.

### Secure Boot

Secure Boot can stay on, with the factory Microsoft keys. The USB starts from Debian's Microsoft-signed shim (`BOOTX64.EFI`), which loads Debian's signed GRUB, which loads the signed kernel. On that path the live menu is text, so the entries stay readable. The installed system uses the same signed chain and keeps its own GRUB theme. Do not clear the Secure Boot keys.

On the ASUS Vivobook S16, the one-time boot menu is F8 or Esc. If the USB is missing from that menu, temporarily turn off the other boot entries. On that test machine those entries came back after install. If you also boot Windows, check that Windows Boot Manager is still listed.

### Fast Boot and Windows Fast Startup

These are two different settings.

**Fast Boot** is in firmware. It skips USB startup, so the stick never appears. Set Fast Boot to Disabled, save, and try the boot menu again.

**Windows Fast Startup** is in Windows. It hibernates the Windows disk instead of shutting down. That can hide disks and break a later dual boot. In Windows:

1. Open Control Panel → Power Options → **Choose what the power buttons do**.
2. Click **Change settings that are currently unavailable**.
3. Clear **Turn on fast startup**. Save.
4. Shut down fully. Hold Shift while you click Shut down.

### BitLocker

If Windows uses BitLocker or device encryption, save the recovery key **before** you change Secure Boot, switch RAID to AHCI, or resize the Windows partition. A firmware or partition change can boot Windows into a blue recovery screen that asks for that key.

The key is often in your Microsoft account, or your organization has it. You can suspend protection for the next boot and turn it back on from Windows afterward. In an administrator PowerShell window: `manage-bde -protectors -disable C:`.

### RAID / Intel RST to AHCI

Linux often cannot see a disk that firmware has set to RAID or Intel RST (VMD). The installer needs AHCI.

Look in firmware setup under SATA, VMD, or storage. If the mode is already AHCI, leave it. If it is RAID or Intel RST, and the installer later shows no internal disk, switch it to AHCI.

That switch can stop an existing Windows install from booting. Back up first. If you still need Windows on that disk:

1. In Windows, open an administrator Command Prompt and run `bcdedit /set {current} safeboot minimal`.
2. Reboot into firmware and set the disk mode to AHCI. Save and exit.
3. Let Windows start in Safe Mode.
4. Open an administrator Command Prompt and run `bcdedit /deletevalue {current} safeboot`.
5. Reboot.

If you are erasing the disk and do not need Windows, you still need the disk to show up, so the firmware mode still has to be AHCI. You can skip the `bcdedit` steps.

### Apple Silicon

Not supported. This file is an AMD64 image for Intel and AMD PCs. M1, M2, M3, and later Macs cannot boot it. The planned ARM64 image is a different download, and it is not a Mac image.

Intel Macs can use the Option key, as in the table above.

## 5. Live session and installer

Booting the USB does not install anything. It starts a live desktop. Your internal disk is unchanged until you confirm the install.

**Back up first.** Copy personal files off the computer before you confirm the install. Erase disk deletes every partition on the drive you select. Install alongside keeps the other system and resizes its partition, and that resize can still leave the other system unable to boot. If Windows is encrypted, save the BitLocker recovery key before you start.

1. At the menu titled **Cyberdeck OS Beta 2 (Harrow)**, choose a **Live system** line. The menu prints the live account: user `cyberdeck`, password `cyberdeck`. It lists the 7.3 kernel, the 6.12 kernel, and **Safe graphics**. On an NVIDIA card, use the 6.12 line. Safe graphics is the line that still reaches a desktop when the normal driver does not.
2. Wait for the desktop. The live session logs in by itself as `cyberdeck`. The greeter name is Cyberdeck. On NVIDIA the session is Plasma on X11. On AMD and Intel it is Plasma on Wayland. That account can use `sudo`. This password is only for the live session.
3. Open **Install Cyberdeck OS** on the desktop or in the application menu. That starts Calamares.
4. Walk through Welcome, location, keyboard, partitions, and the user account for the **installed** system. Read the summary. The disk is written when you confirm.

The installed system has no separate root password. The account you create in Calamares is the administrator (`sudo`).

### Full disk or dual boot

The partition screen offers **Erase disk**, **Install alongside**, and **Manual partitioning**.

**Erase disk** deletes the selected drive and installs Cyberdeck OS. The layout is GPT: a 1 MB BIOS boot partition that stays unencrypted, a 512 MB EFI system partition, an unencrypted `/boot`, and one Btrfs root. With encryption on, only the root is LUKS2. Pick this when this computer will only run Cyberdeck OS, or when you have already copied your files off. The finish screen says: remove the USB drive, then restart.

**Install alongside** is the dual-boot choice. It keeps the other operating system and adds Cyberdeck OS on the same disk. A slider shows the two systems side by side. Drag it to choose how much space each one gets, then continue. Leave the other system enough room for its own files. The installer shrinks that system's partition to make the space.

Do this before you choose Install alongside on a Windows PC:

1. Back up anything you still need. The slider changes the size of the Windows partition.
2. Turn off Windows Fast Startup, then shut Windows down fully (hold Shift while you click Shut down). Fast Startup leaves Windows half-hibernated, and the installer cannot safely resize that partition.
3. If Windows uses BitLocker or device encryption, save the recovery key first (often in your Microsoft account). Suspend protection before the install, or Windows can boot to a recovery screen after the partition changes size. In an administrator PowerShell window: `manage-bde -protectors -disable C:`. Turn protection back on from Windows after you have confirmed Windows still boots.

Install alongside needs a GPT disk. A disk that is not GPT is not eligible. Rewriting it as GPT means Erase disk, which removes the other system.

**Manual partitioning** is the advanced choice. Use it when you want to pick the partitions yourself. Leave the other system's partitions in place, and put the Cyberdeck OS Btrfs root in free space on a GPT disk.

The installer stops below a machine sold as **4 GB of RAM** and **64 GB of disk**. It counts gibibytes, and the stop sits a little under those labels, so a 64 GB drive (about 60 GiB) and a 4 GB memory module still pass. A 32 GB disk or 2 GB of RAM does not. That floor is basic use only: turn off Ask Cyberdeck AI, Android, and modern games. A comfortable install is an 8 GB machine with a 128 GB SSD. 16 GB of RAM and a 256 GB NVMe SSD are the recommendation when Ask Cyberdeck AI, gaming, or Android will be used. The offline library belongs on a separate 1 TB or larger drive. These figures are estimates to be confirmed in RC1 testing. The full list is in [docs/HARDWARE.md](HARDWARE.md).

Encryption is optional. `cryptsetup` is in the image, and it stays off unless you turn it on in the partition step. If you turn it on, store the passphrase somewhere you can read without this disk. There is no recovery if you lose it.

When Calamares finishes, reboot and remove the USB when the computer asks you to. Sign in with the account you created.

The installed system opens **Project Nomad Setup** once, in a terminal, at first login. The live desktop does not open that setup by itself. You can start it later from the menu under the same name. It asks where the `/library` drive lives. You can skip the network parts and come back to them.

### Multi-WAN

If more than one internet connection is up (wired Ethernet plus Wi-Fi, or a USB phone tether), Cyberdeck OS spreads new outbound connections across the ones that can actually reach the internet. A link that is connected but has no internet is left out. If a link drops, new connections use the ones that remain. With only one healthy link, routing stays ordinary.

This is not single-stream bonding. The kernel hashes each connection, including its ports, so two downloads can use two links. One download, or one video, is not split across links.

A VPN that takes the default route is left in charge. Split-tunnel VPNs keep their own routes.

It is on by default. `cyberdeck-multiwan status` prints the links and the route. To turn it off, set `ENABLED=no` in `/etc/cyberdeck/multiwan.conf`. `sudo cyberdeck-multiwan off` does the same and removes the extra route. `sudo cyberdeck-multiwan on` turns it back on.

### Project Nomad from another computer

On this computer, open http://127.0.0.1:8080. That address does not ask for a password.

From another computer on the same network, open https:// and this computer's address, port 8443. Accept the self-signed certificate once. The login is a Cyberdeck account that can use sudo, or an account in the `cyberdeck-admin` group. It is the same password as signing in to the desktop. The password is not sent in cleartext. The public internet cannot reach this port.

`cyberdeck-nomad-gate status` prints that choice. `sudo cyberdeck-nomad-gate off` closes remote Nomad and also stops Open WebUI on port 3443. The local Nomad page at http://127.0.0.1:8080 keeps working. `sudo cyberdeck-nomad-gate on` turns the gate back on.

Open WebUI is https://127.0.0.1:3443 on this computer, and https://&lt;this-computer&gt;:3443 from the LAN. It uses that same Cyberdeck login. The browser asks once. After the password is accepted, the gate sets a cookie and tells Open WebUI who signed in on later requests, including its own API and websocket calls. Those calls carry Open WebUI's token instead of the password, so the password is not asked again. The first administrator to open it becomes the WebUI admin. Later accounts wait until that admin approves them. The desktop icon opens this address. Port 3000 is not a second way in: the firewall rejects it for every account except root and the gate. The nginx worker is not in the `shadow` group, because that group can read every password hash. A small root program checks the password instead. The account created at install is not in the `docker` group. Docker commands ask for the administrator password.

### Meshtastic

`meshtasticd` serves Meshtastic Web at https://localhost:9443. The certificate is self-signed and created the first time the service starts. Open that address and accept the certificate once. The TCP API is port 4403. The firewall allows 4403 and 9443 from this computer and from the local network, and drops them from the public internet.

## 6. Troubleshooting

### The USB is not in the boot menu

- Reboot and tap the boot-menu key earlier. Use a USB port on the computer itself, not a hub. On a desktop, try a USB 2.0 port on the back.
- Turn firmware **Fast Boot** off, and turn off Windows Fast Startup, then shut Windows down fully (hold Shift).
- Leave Secure Boot on and try the UEFI USB entry. The Vivobook test booted with Secure Boot Active. If the USB still will not start, temporarily disable the other boot entries, or open the F8/Esc boot menu. Those entries come back after install.
- In firmware setup, enable USB boot. On Acer and some Toshiba models, enable the F12 boot menu.
- Rufus must be in **DD Image mode**, or the stick was written with Etcher or `dd`. A file copy of the ISO does not boot. Ventoy is the exception: the ISO is a file, and the Ventoy installer prepared the stick.
- Recreate the stick. Then try the other firmware mode (UEFI if you used legacy, or legacy/CSM if you used UEFI).

### Black screen

UEFI boots with GRUB. Legacy BIOS boots with Syslinux. The edit is the same idea on both, and it lasts for this boot only.

The AMD64 menu also has **Live (safe graphics)**, which already adds `nomodeset`, and a failsafe entry. ARM64 and Raspberry Pi images do not use this menu.

**UEFI (GRUB).** Highlight the Live system line and press `e`. Find the line that starts with `linux`. At the end of that line, add a space and `nomodeset`. Press Ctrl+X or F10 to boot.

**Legacy BIOS (Syslinux).** Highlight the Live line and press Tab. The boot command appears at the bottom of the screen. At the end of that line, add a space and `nomodeset`. Press Enter to boot.

`nomodeset` tells the kernel to skip the graphics driver's modesetting, which gets past a blank screen on some GPUs. The picture may be a plain mode until the system is installed and a driver is set up.

If the menu has a fail-safe Live entry, you can try that too. The build's fail-safe options are `noapic noapm nodma nomce nosplash`. You can still add `nomodeset` on that line the same way: `e` then Ctrl+X or F10 in GRUB, or Tab then Enter in Syslinux.

### The boot hangs

- Wait a few minutes. The first live boot unpacks a large image.
- Reboot and choose the other **Live system** kernel line.
- Add `nomodeset`, or use the fail-safe entry, as above.
- Unplug extra USB devices (printers, external disks, dongles) and try again.
- Write the USB again, after the checksum matches.

### Wi-Fi does not connect

The live desktop uses NetworkManager. Use the network icon in the panel.

- Confirm the radio is on (a hardware switch or a key such as Fn plus a wireless key).
- Forget the network and join it again.
- If the router offers both WPA2 and WPA3, set this connection to WPA2 (`wpa-psk`). Forget the network once after that so the saved address is the stable one. The image turns scan MAC randomization off and uses a stable connection MAC. Mixed WPA2/WPA3 networks have failed after they associate when that is left on automatic.
- Reboot and choose the Live system line for the Debian 13 kernel (`6.12.118+deb13-amd64` on the current image). That kernel is the fallback for Wi-Fi chips that misbehave on the newer one. This was reported on an Asus Vivobook S16 with an MT7922 (`mt7921e`).
- Plug in Ethernet if you can. The installer does not need Wi-Fi.

## 7. NVIDIA driver on an installed system

Debian 13 (trixie) publishes `nvidia-driver` 550.163.01. That is the driver an already installed Beta 2 system has. Plasma on Wayland needs a newer one. This update does not reinstall the OS.

The package installs NVIDIA's open kernel modules for the running kernel from NVIDIA's Debian 13 CUDA repository, branch **595.112.13**, pinned with `nvidia-driver-pinning-595`. The repository is `https://developer.download.nvidia.com/compute/cuda/repos/debian13/x86_64/` and the apt line uses a `signed-by` keyring. Branch 620 is in that same repository and is not the pin. The result has not been tested on hardware.

Download the `cyberdeck-nvidia-update` artifact from the build, then check it:

```sh
sha256sum -c --ignore-missing SHA256SUMS
sudo apt-get install ./cyberdeck-nvidia-update_*_all.deb
sudo cyberdeck-nvidia-update
```

`sudo` asks for your password. The tool does not install passwordless sudo. It logs to `/var/log/cyberdeck-nvidia-update.log`. It does not change the login session until you reboot. After reboot, a driver whose major version is 565 or newer selects Plasma (Wayland) unless you already picked a different session in the greeter, or you boot with `cyberdeck.session=x11`.

A 4K HDMI panel whose EDID has no 2560x1440 mode cannot take an xrandr custom mode (the X server returns BadMatch). The X11 workaround is `nvidia-settings` GPU scaling, `ViewPortIn=2560x1440` inside `3840x2160`, from `~/.config/autostart/rig-1440-scaling.desktop`. That command does not work on Wayland. The updater leaves the saved command for X11 logins and, on Wayland, asks KWin for a listed 2560x1440 mode when the output has one. Otherwise it asks for 3840x2160 at 150% scale. 3840 divided by 1.5 is 2560, and 2160 divided by 1.5 is 1440, so the desktop is the same size. The X11 autostart does not run that `nvidia-settings` command under Wayland.

The same command installs the theme watcher. Auto day/night stays on for a light theme and turns off when the color scheme or the global theme is dark. GTK is set to `Breeze` or `Breeze-Dark` with that change, including `gtk-application-prefer-dark-theme`, so Electron apps that follow the system do not stay light. A user autostart file `~/.config/autostart/cyberdeck-theme.desktop` with `Hidden=true` is removed so the watcher can run. A dark theme is still left alone.

Reboot after the command finishes. If Secure Boot is on and no Machine Owner Key is enrolled, the updater stops before it changes packages, or it asks for a one-time MOK password in a terminal. Enroll that key on the blue screen. Skipping the screen can leave the display blank.

To go back to Debian's 550 driver and the X11 session, including the original viewport autostart:

```sh
sudo cyberdeck-nvidia-rollback
```

Reboot after rollback. SDDM is not restarted for you.

From the tarball instead of the deb:

```sh
tar -xzf cyberdeck-nvidia-update-*.tar.gz
cd cyberdeck-nvidia-update-*
sudo ./install.sh
sudo cyberdeck-nvidia-update
```

---

This guide is documentation for Cyberdeck OS and is licensed under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/).
