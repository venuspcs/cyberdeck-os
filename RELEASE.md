Cyberdeck OS Beta 1 (Plow) is a public AMD64 pre-release. This is build 3, commit `f0bf725`. The joined ISO SHA256 is `d808c4cad1807eccc247b537668aca5582d076b6ef330fbd62f1ced83fb825c8`.

Richard Colbert tested it on an Asus Vivobook S16 (M5606WA), Ryzen AI 9 HX 370, with Secure Boot on and the factory Microsoft keys. The live USB booted, the install finished, the installed system booted, and the Nomad first-boot install completed clean.

The USB starts from Debian's Microsoft-signed shim and Debian's signed GRUB. Build 3 shows a text menu on the USB so the entries stay readable with Secure Boot on. The installed system's boot path is unchanged.

The live desktop has the manual and one Install Cyberdeck OS icon. The installed desktop does not have an installer icon.

## Download and check

GitHub stores each file under 2 GB. The ISO is split into three parts. Download all of them, and `SHA256SUMS`, from this release:

- `cyberdeck-os-amd64-amd64.hybrid.iso.part-aa`
- `cyberdeck-os-amd64-amd64.hybrid.iso.part-ab`
- `cyberdeck-os-amd64-amd64.hybrid.iso.part-ac`
- `SHA256SUMS`

Put them in one empty folder.

### Linux

```sh
grep -F '.part-' SHA256SUMS | sha256sum -c -
cat cyberdeck-os-amd64-amd64.hybrid.iso.part-* > cyberdeck-os-amd64-amd64.hybrid.iso
sha256sum -c SHA256SUMS
```

The first check covers the parts only. The second check covers the parts and the joined ISO. Every line should say `OK`. Do not write the USB if a line says `FAILED`.

### Windows

Open PowerShell in that folder. Repeat the hash command for `part-ab` and `part-ac`.

```powershell
Get-FileHash -Algorithm SHA256 .\cyberdeck-os-amd64-amd64.hybrid.iso.part-aa
cmd /c copy /b cyberdeck-os-amd64-amd64.hybrid.iso.part-aa+cyberdeck-os-amd64-amd64.hybrid.iso.part-ab+cyberdeck-os-amd64-amd64.hybrid.iso.part-ac cyberdeck-os-amd64-amd64.hybrid.iso
Get-FileHash -Algorithm SHA256 .\cyberdeck-os-amd64-amd64.hybrid.iso
```

PowerShell prints the hash in uppercase. `SHA256SUMS` uses lowercase. They are the same value. Compare each part, then the joined ISO, with the matching line in `SHA256SUMS`.

## Write the USB

The joined file is about 4.5 GB. Use a USB drive of 8 GB or larger. Writing it erases that drive. Unplug other USB disks so you do not pick the wrong one.

- **balenaEtcher:** select the joined ISO, select the USB, and flash it.
- **Rufus:** select the joined ISO and choose **DD Image** mode, not ISO mode.
- **Ventoy:** if the stick is already a Ventoy disk, copy the joined ISO onto it. Do not flash the ISO over Ventoy.
- **Linux `dd`:** `sudo dd if=cyberdeck-os-amd64-amd64.hybrid.iso of=/dev/sdX bs=4M status=progress conv=fsync`, replacing `sdX` with the USB disk from `lsblk`.

## Boot

Restart and open the one-time boot menu (often F8, F12, or Esc). Choose the USB. UEFI is the normal path. Legacy BIOS works when the firmware offers it.

Secure Boot can stay on. The ASUS Vivobook S16 test booted the live USB and the installed system with Secure Boot Active and the factory keys. On that machine, if the USB will not start, temporarily turn off the other boot entries or use the F8/Esc menu. Those entries came back after install on that machine. If you also boot Windows, check that Windows Boot Manager is still listed afterward.

## Live session and install

The live desktop signs in by itself as `cyberdeck`. Nothing is written to the internal disk until you confirm the install. Back up your files first.

Open **Install Cyberdeck OS**. The live desktop shows that icon and the manual. Choose erase disk, install alongside, or manual partitioning. The installer stops below a machine sold as 4 GB of RAM and 64 GB of disk. Encryption, if you turn it on, is a passphrase. Write the passphrase down.

## First boot

Remove the USB when the installer says to reboot. After you boot the internal disk, **Project Nomad Setup** can download the offline library. It asks first. Nothing is pulled until you agree. If a registry refuses one image, the others still try. MeshCore Web and Vaultwarden are left out on purpose. If an old MySQL folder has a different password, the setup reuses the saved password or prints a one-line command to move that folder aside.

On this computer:

- Nomad admin is http://127.0.0.1:8080 with no password.
- Open WebUI is https://127.0.0.1:3443. Sign in with the account you created. Accept the certificate once. The first administrator becomes the WebUI admin.

From another computer on the same local network:

- Nomad is https://&lt;this-computer&gt;:8443
- Open WebUI is https://&lt;this-computer&gt;:3443

Both ask for a Cyberdeck account that can use sudo, or one in the `cyberdeck-admin` group. That is the same password as the desktop login. The public internet cannot reach these ports, on IPv4 or IPv6.

The account created at install is not in the `docker` group. Install Extras, Project Nomad Setup, and other administrator tools ask for that password.

## System requirements

These figures are estimates. RC1 testing will confirm them.

- **Bare minimum to boot and install:** a machine sold as 4 GB of RAM and 64 GB of disk. Basic use only. Turn off Ask Cyberdeck AI, Android, and modern games. The installer counts gibibytes and stops a little under those labels, so that machine still passes. A 32 GB disk or 2 GB of RAM does not.
- **Minimum:** a 64-bit 4-core Intel or AMD CPU from about 2015 or newer, 8 GB RAM, a 128 GB SSD not counting the offline library, a Vulkan-capable GPU (Intel HD 500 or newer, AMD GCN or newer, NVIDIA GTX 900 or newer), and UEFI firmware.
- **Recommended:** a 6- to 8-core Ryzen 5000 or Intel 11th gen or newer, 16 GB RAM (the offline AI wants about 4–6 GB free), a 256 GB NVMe SSD, recent AMD or Intel graphics or an NVIDIA RTX, and TPM 2.0 with Secure Boot. TPM unlock is planned for Beta 2. This image's encryption is a passphrase.
- **Offline library:** a separate drive of 1 TB or larger. 4 TB is a comfortable size.
- **ARM64 and Raspberry Pi (Pi 4 and Pi 5)** are on hold, planned for RC1. Other ARM boards through Armbian are planned for version 1.0. x86 boards such as the LattePanda use this AMD64 ISO.

## Changes since Alpha 3 (Hatchet)

### New

- **Multi-WAN load balancing.** Ethernet, Wi-Fi, and a USB tether can be up together. New connections spread across the healthy links. It is on by default. One download stays on one link. `cyberdeck-multiwan status` shows the choice. Turn it off with `sudo cyberdeck-multiwan off` or `ENABLED=no` in `/etc/cyberdeck/multiwan.conf`. A VPN that owns the default route is left alone.
- **Meshtastic web** on https://localhost:9443, with a certificate created on first start. The browser warns once because the certificate is self-signed. The TCP API stays on port 4403. Both are local-network only. The optional Supply Depot Meshtastic page is on port 9445. MeshCore Web is not installed.
- **Power profiles.** Plugged in is Performance. On battery is Balanced. Low battery is Power Saver, and the panel dims.
- **Ocean sound theme** for the live session and for a new account that has not picked another theme.
- **Boot screens.** The live splash says Cyberdeck OS Beta 1 (Plow). GRUB uses the Cyberdeck theme at 1024x768, waits 15 seconds, and the countdown is readable.
- **Desktop icons.** Live: manual, Install Cyberdeck OS, and AIME - Offline AI Agent. Installed: manual, Install Extras, Project Nomad Setup, Open WebUI, and AIME - Offline AI Agent. The AIME icon opens the download page. AIME is not installed.
- Daybreak and Nightwatch photographs, live account and host name `cyberdeck`, Num Lock on, Visual Studio Code under Development, LibreOffice as the default for office documents, a Conky switch, and a Blowfish KWallet.

### Fixes

- Supply Depot pulls each image on its own, retries it, and keeps going if one registry says no. It waits for Nomad admin on port 8080 and handles an old MySQL password without running the password file as a script.
- Install Extras and Project Nomad Setup open a terminal and run the real programs with pkexec.
- Secure Boot is no longer described as experimental.
- The installers print each step and wait if another installer holds the package lock.
- The NVIDIA 550 driver is not installed. It does not build on the 7.3 kernel.

### Security

- Remote Nomad and Open WebUI require your Cyberdeck login over HTTPS (ports 8443 and 3443). Nomad on this computer stays password-free. Open WebUI does not, including here, because that is how it learns who you are. The proxy discards a forged login header.
- The install account is not in the `docker` group.
- Published service ports are limited to the local network on IPv4 and IPv6. The host firewall uses 192.168.0.0/16 and 10.0.0.0/8, not the whole 172.16.0.0/12 range. Rules are put back after Docker starts, and an old address is removed when the network prefix changes. One IPv6 address is not widened into a `/64`.
- fail2ban watches repeated password failures on the gate.
- Only root and the web server can reach Open WebUI's private port on this computer.
- Container images are not downloaded until you agree.

## Tested hardware

- Asus Vivobook S16 (M5606WA), AMD Ryzen AI 9 HX 370, Radeon 890M. Secure Boot on, factory Microsoft keys. Live USB, install, installed boot, and the Nomad first-boot install all completed.

## Known issues

- Meshtastic Web is https://localhost:9443. The browser warns about the self-signed certificate. Accept it once.
- MeshCore Web and Vaultwarden are left out on purpose. MeshCore's registry would not serve the image. Vaultwarden is not part of this installer.
- Remove the USB before the computer reboots at the end of the install. If it boots the stick again, choose the internal disk from the firmware boot menu.
- Kismet, SpeedCrunch, FoxtrotGPS, Briar, and VeraCrypt are not in Debian 13. This image does not add an unsigned repository for them.
- A WPA2/WPA3 mixed router, including some Starlink setups, can still drop after it associates. Set that connection to WPA2 (wpa-psk).
- The Knowledge Base upload and a full `llama3.2:3b` chat were not run on hardware in this build.
- VirtualBox, if you install the extras, expects Secure Boot to stay off.
- Ask Cyberdeck AI, a Security Center, TPM disk encryption, touch features, balenaEtcher inside the image, gaming, Windows apps, Android, and ARM64 are not in Beta 1.

## What this image is

The system identifies itself as Cyberdeck OS Beta 1 (Plow). Daybreak runs from 06:30 to 18:30 local time. Nightwatch is the other hours. The manual opens in Okular. Project Nomad setup can start Dozzle on 127.0.0.1:9999, Qdrant on 127.0.0.1:6333, and the Supply Depot apps except Vaultwarden. The model it pulls is `llama3.2:3b`. The firewall drops incoming traffic and allows outgoing traffic. Snapper keeps four numbered snapshots.

GIMP, Krita, Kdenlive, Audacity, OBS, Calibre, KiCad, Arduino, PlatformIO, the KDE games, RetroArch, PeaZip, GitHub Desktop, Brave, Signal, VS Code, VirtualBox, and Grok Bot download on first boot when the network is up and you agree. They are not inside the ISO.

## Support the creator

Cyberdeck OS is free. Donations are welcome and never required.

- Cash App: <https://cash.app/$richardcolbert72>
- Venmo: <https://venmo.com/u/Richard-Colbert-17>
- X Money: visit [@VeteranPrepper](https://x.com/VeteranPrepper) on X and tap the $ icon
