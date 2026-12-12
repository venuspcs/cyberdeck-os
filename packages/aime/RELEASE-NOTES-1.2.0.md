AIME 1.2.0. Security hardening release: fixes 5 privately reported security issues in the local API, approval dialog, agent sandbox, voice/JARVIS inputs and peer link. Thanks to Nathan ([nathan-v](https://github.com/nathan-v)) for responsible disclosure. Details will follow in security advisories. All users should update.

## Install

1. Install Flatpak, then add Flathub if it is not there yet:
   `flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo`
2. Download `@BUNDLE@` and `SHA256SUMS` from this release.
3. Check the download: `sha256sum -c SHA256SUMS`
4. Install it: `flatpak install --user @BUNDLE@`
5. Open **AIME** from your app menu, or run `flatpak run io.github.venuspcs.AIME`.

## Upgrade from 1.0.10

Chat, memory, and jobs stay on this computer.

`sha256sum -c SHA256SUMS`

`flatpak install --user @BUNDLE@`

Open AIME. The About tab shows 1.2.0.

If you use the host helper (`aime-priv`), install the 1.2.0 helper with this update.

Paired machines keep working while one side is still on 1.0.x. Upgrade both when you can.

Remove it with `flatpak uninstall --user io.github.venuspcs.AIME`.

## Security

- AIME never runs as root. The update installs with Flatpak for your user. It does not use sudo.
- The coding agent runs in a sandbox with no network and no access to the host.
