AIME 1.0.9. Peers stay listed when a check misses, Local AI is easier to scan, and chat on Auto answers without a hidden thinking pause.

## What changed

- Test and Save check a peer address in the background. The window stays usable and says Testing until the check finishes.
- A network scan only lists other machines. It does not mark them connected, and it does not warn about a shared name or a moved address. Those happen only after a successful pairing check. A scan ignores this computer's own addresses.
- One missed check keeps a peer for 30 seconds. A wrong pairing code, or the same name as this computer, still removes it at once.
- A dropped connection is Not answering, so you can still save the address after you confirm. It is not treated as a wrong pairing code.
- The model database hides models that are already installed. Show installed lists them with the checkbox off. The count matches the rows on screen.
- Local AI shows Installed Models, the model database, Installed Tools, then Tools. Installed tools stay in Installed Tools unless Show installed is on.
- You can drag column edges in those tables. The widths are remembered. Double-click a divider to fit that column.
- The Tools section no longer has a Find models button. Model search stays on the model database.
- Check 3rd Party Sources is off until you tick it. Only then does AIME search the MCP Registry and Flathub. Recommended tools stay first. Nothing installs until you review the command, and API keys are not written to the install log.
- Voicebox and Chatterbox write a run script for NVIDIA, AMD, or CPU. Piper English voice is marked installed only after the voice files are on disk.
- Chat on Auto uses a small model that does not spend the reply on hidden thinking, and it stays loaded. If a reply is only thinking, or the model fails, the window names the model and the reason.
- "do it", "please do", and "go ahead" approve a job that is waiting, or start the build the last reply offered. A build request writes its job file right away.

## Install

1. Install Flatpak, then add Flathub if it is not there yet:
   `flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo`
2. Download `@BUNDLE@` and `SHA256SUMS` from this release.
3. Check the download: `sha256sum -c SHA256SUMS`
4. Install it: `flatpak install --user @BUNDLE@`
5. Open **AIME** from your app menu, or run `flatpak run io.github.venuspcs.AIME`.

## Upgrade from 1.0.8

Chat, memory, and jobs stay on this computer.

`sha256sum -c SHA256SUMS`

`flatpak install --user @BUNDLE@`

Open AIME. The About tab shows 1.0.9.

Remove it with `flatpak uninstall --user io.github.venuspcs.AIME`.

## Security

- AIME never runs as root. The update installs with Flatpak for your user. It does not use sudo.
- Stopping the previous AIME only signals an AIME server or another AIME Flatpak instance.
- The coding agent runs in a sandbox with no network and no access to the host.
- A third-party tool is not installed until you review the command. API keys are not written to the install log.
