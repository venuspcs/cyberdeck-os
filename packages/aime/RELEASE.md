AIME 1.0.7.1 replaces a leftover 1.0.6 or 1.0.7 process after an upgrade. It is a draft until it is published. Version 1.0.7 is the current public release.

## What changed

- After `flatpak update`, AIME stops the older copy that was still holding ports 8765 and 8766, then starts the new service. A 401 from that old copy is treated as the wrong build. You do not have to run `flatpak kill` first.
- Each Local AI list has its own drag handle, and the height stays. That includes Installed Models, Installed Tools, the tools table, Model database results, and the install log.
- Search runs again when you change the words, the size, the category, or "fits this machine". Code search returns code models, and the list says how many matched. The license line stays on one line.
- Saved memory notes are used in every chat. Change or delete them and the next message follows.
- Times use this computer's time zone.
- Rebuild an app or a website from a spec, a file, or a screenshot.
- About can check for a newer AIME. You pick Manual, Daily, Weekly, Monthly, or Never. Nothing downloads until you confirm. The file is checked, then installed for your user. The previous bundle is kept. If you are offline, AIME says there is no connection.

## Install

1. Install Flatpak, then add Flathub if it is not there yet:
   `flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo`
2. Download `@BUNDLE@` and `SHA256SUMS` from this release.
3. Check the download: `sha256sum -c SHA256SUMS`
4. Install it: `flatpak install --user @BUNDLE@`
5. Open **AIME** from your app menu, or run `flatpak run io.github.venuspcs.AIME`.

## Upgrade from 1.0.7, 1.0.6, or 1.0.2

Chat, memory, and jobs stay on this computer. Install the new file the same way:

`sha256sum -c SHA256SUMS`

`flatpak install --user @BUNDLE@`

Open AIME. If an older copy is still running, this version stops it and takes the port.

To go back, install the older bundle with `flatpak install --user` again. About can also roll back to the previous bundle it kept.

Flatpak fetches the freedesktop 25.08 runtime from Flathub when you do not already have it. AIME uses Ollama on the same computer for its models, and it does not download a model until you agree.

Remove it with `flatpak uninstall --user io.github.venuspcs.AIME`.

## Security

- AIME never runs as root. The update installs with Flatpak for your user. It does not use sudo.
- Stopping the previous AIME only signals an AIME server or another AIME Flatpak instance. It does not kill other programs.
- The coding agent runs in a sandbox with no network and no access to the host. It cannot use your session bus, and it only sees the project folder you gave it.
