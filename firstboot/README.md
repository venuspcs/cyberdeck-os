# firstboot/

The first-boot Project Nomad installer and the stubs around it.

`cyberdeck-nomad-setup` asks whether `/library` is a folder on the boot drive or another disk. Another disk can be formatted as Btrfs or used as-is. The mount is written to `fstab` by UUID, and Docker is ordered with `RequiresMountsFor=/library`. The compose file it writes keeps Nomad admin on port 8080, Open WebUI on port 3000, and Ollama on `127.0.0.1:11434`. If an NVIDIA or AMD display device is present it offers a one-click package install (NVIDIA driver and CUDA toolkit, or Debian's `rocminfo` for AMD). Container images are pulled only when the user says yes and a network is up.

`cyberdeck-welcome` is a stub aside from compressed memory. The Control Panel (RC2) lives in `control-panel/`. Welcome prints the TODO for themes, Wi-Fi, and the password screen, offers the zram size once, then runs the Nomad installer. Calamares collects the account password. NetworkManager is on the image for Wi-Fi.

`cyberdeck-zram` is the compressed-memory switch for every machine (laptop or desktop, any GPU). The image ships `systemd-zram-generator` with zram at 50% of RAM, zstd, swap priority 100, and starts that swap at boot. The switch can turn that off or pick 25% or 75%. The change goes through pkexec, so the administrator password is required.

AIME is not part of this image. There is no AIME package, helper, or first-boot installer. The live desktop and a new account's desktop have **AIME - Offline AI Agent**, which opens the address in `aime-url` in the browser.

Nothing here is a finished Welcome app or Control Panel.

Requirements: [docs/SPEC.md](../docs/SPEC.md), sections 5, 8, and 10.
