AIME 1.0.8. Two machines can pair with a code you type on both. An upgrade replaces an older copy that is still holding the port.

## What changed

- Type the same pairing code on both computers. Saving a peer stores that code. Ticking LAN access with no code yet generates one and shows it.
- The peer port opens once the code is set. Only an address you add is allowed to connect, and only on a private network.
- After an upgrade, AIME stops an older copy that still answers on port 8765, including one that returns unauthorized, then starts the new service.
- JARVIS Mode starts on. If you already turned it off, it stays off.
- When the service refuses a request, the window shows that message.

## Install

1. Install Flatpak, then add Flathub if it is not there yet:
   `flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo`
2. Download `@BUNDLE@` and `SHA256SUMS` from this release.
3. Check the download: `sha256sum -c SHA256SUMS`
4. Install it: `flatpak install --user @BUNDLE@`
5. Open **AIME** from your app menu, or run `flatpak run io.github.venuspcs.AIME`.

## Upgrade from 1.0.7 or 1.0.6

Chat, memory, and jobs stay on this computer.

`sha256sum -c SHA256SUMS`

`flatpak install --user @BUNDLE@`

Open AIME. If an older copy is still running, this version stops it and takes the port.

Remove it with `flatpak uninstall --user io.github.venuspcs.AIME`.

## Security

- AIME never runs as root. The update installs with Flatpak for your user. It does not use sudo.
- Stopping the previous AIME only signals an AIME server or another AIME Flatpak instance.
- The coding agent runs in a sandbox with no network and no access to the host.
