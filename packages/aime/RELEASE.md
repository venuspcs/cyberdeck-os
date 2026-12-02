AIME 1.0.2 fixes the talk key on Debian and Cyberdeck OS. The Flatpak asks the host shell where qdbus6 is, then runs that program. It no longer falls through to the qtchooser qdbus, which cannot find Qt.

## Install

1. Install Flatpak, then add Flathub if it is not there yet:
   `flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo`
2. Download `@BUNDLE@` and `SHA256SUMS` from this release.
3. Check the download: `sha256sum -c SHA256SUMS`
4. Install it: `flatpak install --user @BUNDLE@`
5. Open **AIME** from your app menu, or run `flatpak run io.github.venuspcs.AIME`.

Flatpak fetches the freedesktop 25.08 runtime from Flathub when you do not already have it. AIME uses Ollama on the same computer for its models, and it does not download a model until you agree.

Remove it with `flatpak uninstall io.github.venuspcs.AIME`.

## Security

- AIME never runs as root. Anything that needs root asks for your password through your desktop's own prompt, every time. AIME does not keep that password.
- The coding agent runs in a sandbox with no network and no access to the host. It cannot use your session bus, and it only sees the project folder you gave it.
