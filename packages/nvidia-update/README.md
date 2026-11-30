# NVIDIA driver update

In-place update for a Cyberdeck OS system that is already installed. It does not reinstall the OS and it does not switch the login session until the next reboot.

Debian 13 publishes `nvidia-driver` 550.163.01. This package pins **595.112.13** from NVIDIA's Debian 13 CUDA repository:

`https://developer.download.nvidia.com/compute/cuda/repos/debian13/x86_64/`

The apt source uses a `signed-by` keyring. `nvidia-driver-pinning-595` keeps apt on the 595 branch. The kernel modules are `nvidia-kernel-open-dkms` (the open modules). This has not been tested on hardware.

## Install

```sh
sha256sum -c SHA256SUMS
sudo apt-get install ./cyberdeck-nvidia-update_*_all.deb
sudo cyberdeck-nvidia-update
```

`sudo` asks for your password. Nothing in this package adds passwordless sudo. The log is `/var/log/cyberdeck-nvidia-update.log`.

Tarball:

```sh
tar -xzf cyberdeck-nvidia-update-*.tar.gz
cd cyberdeck-nvidia-update-*
sudo ./install.sh
sudo cyberdeck-nvidia-update
```

Reboot when the command finishes. A driver major version of 565 or newer selects Plasma (Wayland). Older drivers, an unknown version, and `cyberdeck.session=x11` stay on Plasma (X11). A greeter choice that differs from the last automatic choice is kept.

If Secure Boot is enabled and no DKMS Machine Owner Key is enrolled, the updater refuses to change packages unless it is running in a terminal where it can queue MOK enrollment. Enroll the key on the blue screen after reboot.

## 2560x1440 on a 4K HDMI panel

Some HDMI TVs advertise 3840x2160 and not 2560x1440. An xrandr custom mode is rejected with BadMatch. The X11 setup uses GPU scaling:

`nvidia-settings --assign CurrentMetaMode="… 3840x2160_60 { ViewPortIn=2560x1440, ViewPortOut=3840x2160+0+0 }"`

That autostart is `~/.config/autostart/rig-1440-scaling.desktop`. It does not work on Wayland. The updater saves the command. X11 logins still run it. Wayland logins do not. On Wayland, `cyberdeck-display-scale` asks KWin (`kscreen-doctor`) for a listed 2560x1440 mode when the output has one, and otherwise for 3840x2160 at 150% scale. That scale is a 2560x1440 desktop (3840/1.5 and 2160/1.5).

## Rollback

```sh
sudo cyberdeck-nvidia-rollback
```

This puts Debian's 550 driver back, selects Plasma (X11) for the next boot, and restores the X11 viewport autostart plus the KScreen and `kdeglobals` files saved before the update. Reboot. The display manager is not restarted by the script.
