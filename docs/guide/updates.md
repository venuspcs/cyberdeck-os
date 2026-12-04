# Updates

**Status: written for Beta 3 (Scythe), with the Beta 3.1 apt repository added.**

`unattended-upgrades` installs Debian security and stable updates. It does not reboot the machine for you. Backports stay available for the kernel, Mesa, and most firmware. `firmware-mediatek` stays on Debian 13.

A Beta 3.1 install already has the Cyberdeck apt repository. `cyberdeck-archive-keyring` owns the source file and the pin, so Cyberdeck packages win over Debian when both ship the same name. An older machine adds the repository with the steps in [docs/apt-repo.md](../apt-repo.md). Do not paste a second `cyberdeck.sources` over the one the package installed.

Flatpak updates run from a daily timer. Discover shows package and Flatpak updates. Apt takes a Snapper snapshot before it changes packages.

Google Chrome, Docker CE, Brave, Signal, VS Code, VirtualBox, and Grok Bot update from their own signed repositories after **Install Extras** has added those repositories.

This guide is licensed under [CC BY 4.0](../../LICENSE-docs).
