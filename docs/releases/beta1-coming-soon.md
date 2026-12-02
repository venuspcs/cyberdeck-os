# Cyberdeck OS Beta 1 "Plow"

**Status: hardware test.** Build 3 is not a public release yet. The list below is what that image contains, including the signed Secure Boot chain and one live installer icon.

This note is licensed under [CC BY 4.0](../../LICENSE-docs). Copyright (c) 2026 the Cyberdeck OS maintainers.

## New features

- **Multi-WAN load balancing (headline).** Wired Ethernet, Wi-Fi, and a USB tether can be up together. New connections are spread across the healthy links. It is on by default. This is per-flow routing, not single-stream bonding: one download stays on one link, and two downloads can use two links. `cyberdeck-multiwan status` shows the choice. Turn it off with `sudo cyberdeck-multiwan off`, or set `ENABLED=no` in `/etc/cyberdeck/multiwan.conf`. A VPN that owns the default route is left alone.
- **Meshtastic web on port 9443.** `meshtasticd` serves https://localhost:9443 with a certificate it creates the first time it starts. Accept that certificate once. The TCP API stays on port 4403. Both are reachable from this computer and the local network, and the firewall drops them from the public internet. The optional Supply Depot Meshtastic page is on port 9445 so it does not take 9443. MeshCore Web, when its image can be pulled, is on 9444.
- **Power profiles.** Plugged in is Performance. On battery is Balanced. Low battery is Power Saver, and the panel dims.
- **Ocean sound theme.** Ocean is the sound theme for the live session and for a new account, including login and logout, when that account has not picked a different theme.
- **Boot screens.** The live splash says Cyberdeck OS Beta 1 (Plow) and sits above the menu. GRUB uses the Cyberdeck theme at 1024x768, waits 15 seconds, and the countdown is readable. The installed system uses that theme too.
- **Desktop icons.** The live desktop has the manual, Install Cyberdeck OS, and AIME - Offline AI Agent. The installed desktop has the manual, Install Extras, Project Nomad Setup, Open WebUI, and AIME - Offline AI Agent. The AIME icon opens the download page. AIME is not installed.

Also in this image: the Daybreak and Nightwatch photographs as the wallpapers, the live account and the host name `cyberdeck`, Num Lock on, Visual Studio Code filed under Development, LibreOffice as the default for office documents, a Conky on/off switch, and a Blowfish KWallet.

## Fixes

- Supply Depot pulls each image on its own and retries it, so one registry refusal does not cancel the rest. It keeps meshcore-web. It waits for Nomad admin on port 8080. If an old MySQL folder was created with a different password, setup reuses the saved password or prints a one-line command to move that folder aside. The password file is read as data. It is not executed.
- Install Extras and Project Nomad Setup open a terminal and run the real `/usr/sbin` programs with pkexec, so the desktop can find them.
- Secure Boot is no longer described as experimental. It can stay on. On the ASUS Vivobook S16 test machine, if the USB will not start with Secure Boot on, temporarily turn off the other boot entries or use the F8/Esc boot menu. On that machine those entries come back after install.
- The installers print each step, and they wait if another installer holds the package lock.
- The NVIDIA 550 driver is removed and is not installed. It does not build on the 7.3 kernel. A working NVIDIA driver is not part of Beta 1.

## Security

- Nomad admin on this computer stays http://127.0.0.1:8080 with no password. From another computer on the local network it is https://&lt;this-computer&gt;:8443. Sign in with a Cyberdeck account that can use sudo, or one in the `cyberdeck-admin` group. That is the same password as the desktop login.
- Open WebUI uses that same login at https://127.0.0.1:3443, including on this computer, because that is how it learns who you are. The desktop icon opens that address. The proxy fills in your account and throws away a copy of that header sent by the browser. The first administrator to open it becomes the WebUI admin. Later accounts wait for approval.
- The account created at install is not in the `docker` group. Docker asks for the administrator password. Nomad Setup, Install Extras, and the other administrator tools still run that way.
- Meshtastic, Nomad, and the other published service ports are limited to the local network on IPv4 and IPv6. The public internet is blocked. The host firewall allows 192.168.0.0/16 and 10.0.0.0/8, not the whole 172.16.0.0/12 range. The rules are put back after Docker starts, and an old address is removed when the network prefix changes. One IPv6 address is not widened into a `/64`.
- fail2ban watches repeated password failures on the gate.
- Only root and the web server user can reach Open WebUI's private port on this computer, so another local program cannot forge the login header.
- Container images are not downloaded until you agree. After you have agreed, the localhost-only binds are applied again when the computer boots.

## Next up

**Beta 2:** Ask Cyberdeck AI, a Security Center, a Welcome wizard, disk encryption with TPM2, an NVIDIA driver that builds on this kernel, touch features, and balenaEtcher.

**RC1:** gaming, Windows apps, Android, and ARM64, including Raspberry Pi.

**Version 1.0** is aimed at before Christmas 2026.

Those later items are the plan. They are not in Beta 1.
