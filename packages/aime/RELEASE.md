AIME 1.0.10. The in-app updater can install a new bundle from inside the Flatpak, and Check 3rd Party Sources searches in the background with a visible status line.

## What changed

- About → Download and install runs Flatpak on the host, so it works from inside the AIME Flatpak. The bundle path is one the host can open. After a successful install or rollback, AIME tells you to restart.
- Ticking Check 3rd Party Sources immediately searches the MCP Registry and Flathub in the background and refreshes the Tools table. A status line says when it is searching, what it found, or why it failed.
- A Search 3rd party sources button sits next to Refresh hardware. It is off while the box is off. Unticking hides the 3rd-party rows. Recommended tools stay first.

## Install

1. Install Flatpak, then add Flathub if it is not there yet:
   `flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo`
2. Download `@BUNDLE@` and `SHA256SUMS` from this release.
3. Check the download: `sha256sum -c SHA256SUMS`
4. Install it: `flatpak install --user @BUNDLE@`
5. Open **AIME** from your app menu, or run `flatpak run io.github.venuspcs.AIME`.

## Upgrade from 1.0.9

Chat, memory, and jobs stay on this computer.

`sha256sum -c SHA256SUMS`

`flatpak install --user @BUNDLE@`

Open AIME. The About tab shows 1.0.10.

If About → Download and install failed on 1.0.9 with a missing `flatpak` command, install this bundle from a terminal the same way, or wait for this build and use Check for updates from a copy that already has the fix.

Remove it with `flatpak uninstall --user io.github.venuspcs.AIME`.

## Security

- AIME never runs as root. The update installs with Flatpak for your user. It does not use sudo.
- Stopping the previous AIME only signals an AIME server or another AIME Flatpak instance.
- The coding agent runs in a sandbox with no network and no access to the host.
- A third-party tool is not installed until you review the command. API keys are not written to the install log.
