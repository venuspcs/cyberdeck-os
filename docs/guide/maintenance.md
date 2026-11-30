# Maintaining the OS and Nomad

**Status: written for Beta 2 (Harrow).**

## Wi-Fi

The image turns Wi-Fi power saving off (`wifi.powersave = 2`) and sets `options mt7921e disable_aspm=1` for the MediaTek MT7922. Scans and connections use one stable MAC (`wifi.scan-rand-mac-address=no` and `wifi.cloned-mac-address=stable`). MediaTek firmware stays on Debian 13, not backports.

On a WPA2/WPA3 mixed router such as Starlink, if the link drops after it associates, edit the connection and set security to WPA2 (`wpa-psk`). Forget the network once after upgrading so the stable MAC is saved.

If the backports kernel still cannot join, boot the menu line that contains `6.12`.

## Clock and wallpaper

Auto day/night stays on while the color scheme and the global theme are light. Daybreak runs from 06:30 until 18:30 in the timezone the desktop is using, with the BreezeLight colors. Nightwatch is every other time, with the BreezeDark colors. GTK follows that change: `gtk-theme` is `Breeze` or `Breeze-Dark`, `color-scheme` is `default` or `prefer-dark`, and `~/.config/gtk-3.0/settings.ini` and `gtk-4.0/settings.ini` get the same theme name and `gtk-application-prefer-dark-theme`. Apps that follow the system, including Electron, then match the desktop.

Choosing a dark color scheme or a dark global theme turns auto day/night off. The colors you picked stay as they are. The wallpaper is set to Nightwatch (`/usr/share/wallpapers/cyberdeck/nightwatch.jpg`) once, and GTK is set to Breeze-Dark so those apps do not remain on the light Breeze theme. Choosing a light scheme or a light global theme turns auto day/night back on. The watcher reads `ColorScheme` and `LookAndFeelPackage` in `~/.config/kdeglobals`. It does not treat the BreezeDark scheme it applied itself as a manual choice. This has not been tested on hardware.

The switch runs at login, again within 15 seconds of a clock, timezone, or theme change, and after the machine resumes. The choice is logged in `~/.local/share/cyberdeck-theme.log`.

9:00 America/Chicago is Daybreak. 21:00 America/Chicago is Nightwatch.

## Time sync

`systemd-timesyncd` is installed and enabled. System Settings can turn NTP on. If it still says it cannot change NTP, run `timedatectl set-ntp true`.

## Manual

The desktop icon **Cyberdeck OS Manual** opens the PDF in Okular. Okular is the default PDF application.

## Snapshots

Snapper keeps the 4 newest numbered snapshots (`NUMBER_LIMIT=4`), which is two pre/post pairs from apt. Apt takes a snapshot before it changes packages.

## NVIDIA driver

An installed system that still has Debian's 550 driver can move to the open 595.112.13 modules without a reinstall. The steps, the Wayland 2560x1440 desktop (3840x2160 at 150% when the panel has no 2560x1440 mode), and the rollback that restores the X11 viewport autostart are in [Install, section 7](../INSTALL.md#7-nvidia-driver-on-an-installed-system). That driver update has not been tested on hardware.

## Support

**Support Cyberdeck OS** in the menu opens X Money, Cash App, and Venmo. Nothing is charged from that window.

This guide is licensed under [CC BY 4.0](../../LICENSE-docs).
