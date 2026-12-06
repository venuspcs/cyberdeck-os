# Cyberdeck OS Beta 3.2 — kernel and NVIDIA

This is the checklist for the published pre-release [v0.6.2-beta3.2](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.2-beta3.2). The image has been built and checked in CI only. It has not been tested on real hardware. A CI result is not a hardware result.

## Kernel

The image default stays the Debian 13 kernel, 6.12. GRUB still highlights that entry (`set default=0` in the live boot hook). The 7.x kernel is not added by this change.

`scripts/test-nvidia-kernel.sh` and the `nvidia-kernel-73` CI job try to build `nvidia-kernel-open-dkms` 595.112.13 against `linux-headers-amd64` from trixie-backports. That job does not change the ISO. The job passed for this published pre-release. A CI pass is not a hardware result. Do not treat 7.x or the 595 modules as part of the image, and do not treat them as confirmed on real hardware.

`installer/cyberdeck-nvidia-kernel-73` stays an opt-in. It is not selected by the installer.

Debian's NVIDIA 550 driver remains the driver the 6.12 image is built around. Safe graphics (nomodeset, Plasma on X11) is already a live menu line.

## Nouveau live entry

The live menu has a line named **Live (nouveau, Secure Boot)**. It is not the default. Its kernel command line does not blacklist nouveau. It blacklists `nvidia`, `nvidia_drm`, `nvidia_modeset`, and `nvidia_uvm`, and it sets `nouveau.modeset=1` and `cyberdeck.nouveau=1`.

The installed blacklist file `cyberdeck-blacklist-nouveau.conf` is not removed by a kernel parameter. When that command line flag is set, `cyberdeck-nouveau-entry` runs before the display manager, comments the blacklist out, and loads nouveau. If nouveau does not bind, the script logs that and still exits 0 so boot continues.

`cyberdeck-gpu` also honours the flag: it does not load the NVIDIA modules, does not write the Xorg file that forces the `nvidia` driver, leaves the blacklist file alone, loads nouveau with modeset on, and points the glx alternative at Mesa. The same nouveau path is used automatically when Secure Boot is on and the proprietary module does not load (unsigned or MOK not enrolled). A later boot where the module loads puts glx back on auto.

This entry has not been tried with Secure Boot on, and it has not been tried on the Rig.

## Hardware checklist

Mark each line pass or fail. Every line is **not tested**.

### Desktop, NVIDIA RTX 3060 Ti (the Rig), Secure Boot off

- Live, 6.12, reaches a desktop on HDMI.
- Live, 7.x: not in this image.
- Safe graphics reaches a desktop.
- Install, then reboot to 6.12.
- Reboot to 7.x: not in this image.
- `nvidia-smi` shows the card on the installed 6.12 system.
- Plasma on X11 and Plasma on Wayland both reach a desktop.
- Suspend and resume come back with a picture.

### Same machine, Secure Boot on

- The nouveau live entry reaches a desktop.
- After install, a MOK enrolls and the proprietary driver loads.
- The GRUB 6.12 fallback still boots.

### Asus Vivobook S16 (AMD)

- Unchanged from Beta 3.1. Still not confirmed on this branch. The earlier "Invalid signature" report was on Beta 3.1 with Secure Boot.

### Getac F110 G5

- The Beta 3.1 checklist still applies. Nothing on that list is confirmed for this branch.

This document is licensed under [CC BY 4.0](../LICENSE-docs).
