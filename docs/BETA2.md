# Cyberdeck OS Beta 2 (Harrow)

Private test image. Version id `beta2`, build 1. Do not tag this `v0.5.0-beta2` and do not publish a release until hardware sign-off.

## In this image

1. AMD (Mesa radeonsi/RADV, `firmware-amd-graphics`), Intel (Mesa iris/ANV, `intel-media-va-driver`, firmware), and NVIDIA (open kernel modules `nvidia-kernel-open-dkms` 595.112.13 from NVIDIA's Debian 13 CUDA repository, pinned with `nvidia-driver-pinning-595`, `nvidia-drm` modeset=1 fbdev=1, `NVreg_PreserveVideoMemoryAllocations=1`, `libnvidia-egl-wayland1`) are in the live image. Debian trixie itself still has `nvidia-driver` 550.163.01. nouveau is blacklisted in modprobe.d and in the initramfs, and the normal boot entries also pass `modprobe.blacklist=nouveau`. That does not name amdgpu or i915. Safe graphics uses `nomodeset` and does not repeat the blacklist parameters. `cyberdeck-gpu` runs at live boot and again before SDDM on the installed system. The 595 driver has not been tested on hardware.
2. Kernel headers stay on Debian 13 6.12. The NVIDIA open module is built for that kernel. Newer kernels are not installed in this image. On an NVIDIA install, GRUB defaults to the 6.12 menu entry id, not entry 0.
3. `kwin-x11` and `xserver-xorg` are installed. On NVIDIA, a driver whose major version is 565 or newer preselects Plasma (Wayland). Older or unknown drivers, `nomodeset`, and `cyberdeck.session=x11` preselect Plasma (X11). A greeter choice that differs from the last automatic choice is kept. `/etc/X11/xorg.conf.d/10-nvidia.conf` selects the nvidia driver. AMD and Intel stay on Plasma (Wayland) and do not get that file.
4. Live GRUB and the installed `/etc/grub.d/40_cyberdeck_safe` both have a Safe graphics entry (`nomodeset` plus `cyberdeck.session=x11`).
5. Live SDDM autologin is the user `cyberdeck`, password `cyberdeck`, shown as Cyberdeck. The boot menu and the console banner print that password.
6. The image build refuses to finish if the 6.12 NVIDIA module (`nvidia.ko` or `nvidia-current.ko`) is missing or if 7.x headers were installed. QEMU covers virtio, std VGA, and simpledrm. It cannot stand in for a discrete NVIDIA GPU. The 595 driver is untested on hardware.
7. The 1 MiB BIOS boot partition is marked `noEncrypt`, so erase-disk encryption is ESP + unencrypted `/boot` + LUKS2 root. UEFI does not put that 1 MiB gap under LUKS.
8. The installer slideshow and the finish-page restart line say to remove the USB drive, then restart.
9. Apt sources are the deb822 file `debian.sources`. `sources.list` has no `deb` lines. A Calamares step writes that again after `sources-final`.
10. Brave is the browser on the ISO. Chrome is fetched about two minutes after boot when the machine is online, and then becomes the default. Firefox ESR is still installed and is not the default.
11. `mimeapps.list` sends documents to LibreOffice, text to Kate, PDF to Okular, pictures to Gwenview, audio and video to VLC, and archives to Ark.

Beta 1 behavior that stays: NumLock on, Discover and the Welcome page, one Install Cyberdeck OS icon on the live desktop and none after install, Secure Boot shim, Ocean sounds, the Nomad gate.

## Deferred

These were approved and are not in this image:

- A small Lite ISO plus a signed Cyberdeck apt repo on GitHub Pages.
- An Install Extras window that lists Suggested Apps, refreshes from that repo, and notifies when an app is new.
- Node.js 24 from NodeSource. Debian's Node is still the one on the image, so DeepSeek Harness and REA are not wired up.
- A trusted local certificate for Meshtastic Web. The daemon still listens on https://localhost:9443 with the certificate it generates itself. The official Meshtastic apt repo is not added yet. MeshCore Web stays out because `ghcr.io/meshcore-dev/meshcore-web` returns 403.
- Optional AI tools (DeepSeek Harness, REA, Ghidra) and optional WinApps with the dockur/windows backend.
- An encrypted install rehearsed in QEMU UEFI. The partition layout is fixed. The rehearsal waits on a built ISO and a full Calamares run.

ARM64 notes, including Pi V3D, Panfrost, Lima, Freedreno, Qualcomm X Elite firmware, and NVIDIA Jetson, Orin, and GB10 open modules, are in [ROADMAP.md](ROADMAP.md). This run does not build ARM.
