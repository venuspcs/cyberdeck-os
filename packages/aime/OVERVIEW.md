# AIME overview and roadmap

Last updated: Dec 14, 2026.

AIME has its own release track. The Cyberdeck OS image plan stays in [docs/ROADMAP.md](../../docs/ROADMAP.md).

## What AIME is

AIME (pronounced Amy) is an offline AI coding agent for your own computer. It uses free local models through [Ollama](https://ollama.com), and it can chat, work on a project you point it at, and speak out loud if you turn voice on. Download a public build from the [releases page](https://github.com/venuspcs/cyberdeck-os/releases). AIME releases use tags like `aime-vX.Y.Z`. This tree is 3.0.0. The latest published tag is [`aime-v3.0.0`](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v3.0.0). AIME 3.0 adds Library ZIM browsing, offline maps, local images, bots and Team, and ARM64 Flatpaks, on top of 2.0 coding jobs and linked computers. The checksum is in that release's SHA256SUMS.

The download is a Flatpak. You install it yourself. On Cyberdeck OS the desktop shortcut **AIME - Offline AI Agent** opens that download page. A Beta 3 full test image can also carry the unpublished 1.0.6 Flatpak. That copy is not one of the release tags below.

## Public versions

These tags are the AIME releases on GitHub. The current public download is [AIME 3.0.0](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v3.0.0).

| Version | Released | What changed |
| --- | --- | --- |
| [aime-v3.0.0](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v3.0.0) | Dec 14, 2026 | Offline chat and coding, Library with full ZIM browsing, linked computers on x86_64 and ARM64 (including Raspberry Pi), offline maps, local image making, bots and Team. Flatpaks: `AIME-3.0.0-x86_64.flatpak` and `AIME-3.0.0-aarch64.flatpak`. |
| [aime-v0.1.0-beta1](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v0.1.0-beta1) | Nov 29, 2026 | First public test build (marked pre-release). An offline coding agent with local Ollama models, plus optional voice: say "Amy" or press the talk key. The notes say to expect bugs, that it was tried on KDE Plasma 6 (Wayland), that the mini window and the global talk key need KDE, that a loud microphone makes voice unreliable, and that the package is x86_64 only. |
| [aime-v1.0.0](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v1.0.0) | Dec 1, 2026 | The published notes are short. They call this the first full release and say it runs on your own computer. They do not list what changed since the beta. |
| [aime-v1.0.1](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v1.0.1) | Dec 1, 2026 | Fixes the talk key on KDE Plasma. Inside the Flatpak, AIME uses the computer's own `qdbus6`. If that program is missing, or if the app cannot reach the computer, the message says which one it is. |
| [aime-v1.0.2](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v1.0.2) | Dec 1, 2026 | Fixes the talk key on Debian and Cyberdeck OS. The Flatpak asks the computer's shell where `qdbus6` is, then runs that program. It no longer falls through to the qtchooser `qdbus`, which cannot find Qt. |
| [aime-v1.0.7](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v1.0.7) | Dec 4, 2026 | Each Local AI list has its own drag handle, and the height stays. Search runs again when you change the words, the size, the category, or "fits this machine," and the list says how many matched. The license line stays on one line. Saved memory notes are used in every chat. Times use this computer's time zone. You can rebuild an app or a website from a spec, a file, or a screenshot. About can check for a newer AIME (Manual, Daily, Weekly, Monthly, or Never); nothing downloads until you confirm, the file is checked, and the previous bundle is kept. |
| [aime-v1.0.8](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v1.0.8) | Dec 5, 2026 | Two machines pair with a code typed on both. LAN access with no code generates one and shows it. The peer port opens once that code is set, and only an address you add is allowed. An upgrade stops an older copy that still holds the port. JARVIS Mode starts on unless it was already turned off. A refused request shows the service's own message. |
| [aime-v1.0.9](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v1.0.9) | Dec 5, 2026 | Peer checks no longer freeze the window or drop a machine after one miss. A scan is not a handshake. Local AI hides what is already installed, remembers column widths, and can search the MCP Registry and Flathub when you ask. Voicebox and Piper install only when the files are actually there. Chat on Auto skips hidden thinking, and "do it" starts the job. The in-app updater on this build can fail with `flatpak not found`. |
| [aime-v1.0.10](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v1.0.10) | Dec 5, 2026 | Fixes the in-app updater `flatpak not found` error from 1.0.9 by running Flatpak on the host. Ticking Check 3rd Party Sources searches in the background, shows a status line, and has a Search button. Unticking hides those rows. Recommended tools stay first. SHA256 of `AIME-aime-v1.0.10-x86_64.flatpak` is `747e063864b03e6624b9f484329fd549f5b0eab71bbf70f2011699f2cdb0e7bd`. |
| [aime-v1.2.0](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v1.2.0) | Dec 8, 2026 | Security hardening release: fixes 5 privately reported security issues in the local API, approval dialog, agent sandbox, voice/JARVIS inputs and peer link. Thanks to Nathan (nathan-v) for responsible disclosure. Details will follow in security advisories. All users should update. The checksum is in the release SHA256SUMS. |
| [aime-v2.0.3](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v2.0.3) | Dec 12, 2026 | First public AIME 2.0: coding jobs from chat that write real files, AIME verifies finished work (the program must run; hardcoded, placeholder and invalid-config results are flagged), loaded models are not refused mid-job, real fallbacks, peer model handoff, NVIDIA detection without nvidia-smi, Bots tab, theme presets. The checksum is in the release SHA256SUMS. |

The 1.0.0, 1.0.1, 1.0.2, 1.0.7, and 1.0.8 notes share the same security lines: AIME never runs as root, and the coding agent runs in a sandbox with no network, no access to the rest of the computer, and only the project folder you gave it. The 1.0.8 notes are on the [release page](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v1.0.8). The [RELEASE.md](RELEASE.md) in this folder describes 1.2.0. The 1.0.10 and 1.0.9 notes are on their [release pages](https://github.com/venuspcs/cyberdeck-os/releases).

## In testing

1.0.5 and 1.0.6 are not public. There is no `aime-v1.0.5` or `aime-v1.0.6` tag, and they are not on the releases page. 1.0.6 was a test build; its work shipped in the public 1.0.7 release.

1.0.3 and 1.0.4 were committed between 1.0.2 and these test builds and were not published. The note written for 1.0.3, still the text of [RELEASE.md on the test branches](https://github.com/venuspcs/cyberdeck-os/blob/aime-1.0.5/packages/aime/RELEASE.md), says it restores chat: the window sends its session token with every message, and Piper voices in a Local AI folder you chose are used when that folder has voice files. The 1.0.4 commit says tool requests become jobs, a failed job keeps its log, and the job runs the model you picked. That commit message is the whole note.

### 1.0.5

Test only, on the `aime-1.0.5` branch. The version commit on Dec 2, 2026 says it makes AMD memory, the local API, and model downloads match what the computer actually has. The code and the later note on the 1.0.6 branch spell that out:

- AMD graphics: a chip with no separate video memory reports the memory it can actually use.
- The checks for the window's tab count and the orb timer were brought in line with the app. An idle orb stays still.
- The privileged helper refuses a storage path that is a symlink.
- A security pass on the API token and session, the jobs API, and which files the app may touch.
- A model database that can find models in the Ollama library and on Hugging Face (GGUF files), show which ones fit this machine, and download the one you picked only after you confirm. The list is saved for offline use. Several models in one download is part of 1.0.6.
- Personal payment links were taken off the About page. Names, handles, and payment links were also removed from the repository on this branch.

[RELEASE.md on the 1.0.5 branch](https://github.com/venuspcs/cyberdeck-os/blob/aime-1.0.5/packages/aime/RELEASE.md) was not rewritten for 1.0.5. It still describes 1.0.3. The list above is from the version commit and from the [1.0.6 branch roadmap](https://github.com/venuspcs/cyberdeck-os/blob/aime-1.0.6/packages/aime/ROADMAP.md), not from a GitHub release. The [RELEASE.md](RELEASE.md) in this folder matches the public 1.0.2 note.

### 1.0.6

Test build, not a public tag. The work is in the public 1.0.7 release. The build lives on the `aime-1.0.6` branch. On Dec 4, 2026 it was confirmed working on real hardware. That check covered multi-select model downloads and the on-screen install log.

Draft notes on that branch still call 1.0.6 the first public release. This page follows the tags that exist today: 1.0.0, 1.0.1, 1.0.2, 1.0.7, and 1.0.8 are the public 1.0 builds. 1.0.6 was not published as a tag. Those draft notes ([RELEASE-NOTES-1.0.6.md](https://github.com/venuspcs/cyberdeck-os/blob/aime-1.0.6/packages/aime/RELEASE-NOTES-1.0.6.md)) also list:

- Local AI keeps Installed Models and the model database usable when the window is small. A splitter and minimum heights keep a pane from collapsing.
- The model database has a checkbox on each row. Download selected asks once and shows the total size.
- "Only models that fit this machine" hides models that do not fit.
- Installed Tools is labeled, still lists a tool that does not fit this machine, and refreshes when a download or install finishes. The install log under the model database shows download progress, and the installed lists refresh when the download finishes.
- Installed tools can be uninstalled after a confirm. Selected models can be uninstalled after a confirm (an Ollama model, or a GGUF file that lives in the AIME data folder).
- Memory and jobs stay across an upgrade. They live in your user data folder, outside the app install. A 1.0.5 file under `~/.local/share/aime` is copied on first launch when the new folder does not already have it. Memory can delete one question or clear chat history, each after a confirm. Notes stay when history is cleared.
- Home → Model starts on Auto and returns to Auto after a chat, task, or job ends.
- Settings → Eyes and hands turns on with **Meta+E** or the voice phrase **activate eyes**. The hotkey cannot be Meta+Space. Mouse and keyboard control stay off until you confirm them.
- Settings sections use a large chevron. The whole header row opens and closes the section.
- The load-balancing line says "when two or more are paired."
- Settings → Look can create, name, save, and apply a theme (colors and fonts). It is stored in the config file and comes back on the next start. The Jarvis theme stays built in.
- The host helper package is labeled with the version in `package.json` (1.0.6) instead of staying labeled 1.0.0.

## 1.2.0

The version in this tree and the current public download. Security hardening release: fixes 5 privately reported security issues in the local API, approval dialog, agent sandbox, voice/JARVIS inputs and peer link. Thanks to Nathan ([nathan-v](https://github.com/nathan-v)) for responsible disclosure. Details will follow in security advisories. All users should update.

## 1.0.10

Published 5 December 2026 as [aime-v1.0.10](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v1.0.10). It fixes the in-app updater `flatpak not found` error from 1.0.9. SHA256 of `AIME-aime-v1.0.10-x86_64.flatpak` is `747e063864b03e6624b9f484329fd549f5b0eab71bbf70f2011699f2cdb0e7bd`. The notes are on that release page.

- About → Download and install runs Flatpak on the host, so it works from inside the AIME Flatpak. After a successful install or rollback, AIME tells you to restart.
- Ticking Check 3rd Party Sources searches in the background and refreshes the Tools table. A status line and a Search 3rd party sources button show what is happening. Unticking hides those rows. Recommended tools stay first.

## 1.0.9

Published Dec 5, 2026, as [aime-v1.0.9](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v1.0.9).

- Test and Save check a peer in the background. A scan only lists other machines, and one missed check keeps a peer for 30 seconds. A dropped connection is Not answering.
- Local AI lists installed models and tools before the catalogs. Installed rows are hidden from the catalogs unless Show installed is on. Columns can be dragged and the widths are remembered.
- Check 3rd Party Sources stays off until you tick it. MCP Registry and Flathub results are not installed until you review the command.
- Voicebox writes a run script for NVIDIA, AMD, or CPU. Piper is marked installed only after the voice files are on disk.
- Chat on Auto uses a small non-reasoning model and keeps it loaded. An empty reply names the model and the reason. "do it" approves a waiting job or the build the last reply offered.

## 1.0.8

Published Dec 5, 2026, as [aime-v1.0.8](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v1.0.8).

- Type the same pairing code on both computers. Saving a peer stores that code. Ticking LAN access with no code yet generates one and shows it.
- The peer port opens once the code is set. Only an address you add can connect, and only on a private network.
- After an upgrade, AIME stops an older copy that still answers on its port, including one that returns unauthorized, then starts the new service.
- JARVIS Mode starts on. If you already turned it off, it stays off.
- When the service refuses a request, the window shows that message.

## 1.0.7

Published Dec 4, 2026, as [aime-v1.0.7](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v1.0.7). The items below were listed as planned on this page before the release. They are in this build.

- On the Local AI tools page, these sections resize vertically only: Installed Models, Installed Tools, the tools table, Model database, and the install log. The sizes are remembered. The default heights are tall enough that rows are visible.
- Model database search can be run again after you change the query, the category, or "fits this machine," without restarting AIME.
- The category filter (for example "code") filters the results, and it shows a result count.
- The License column stays on one line instead of wrapping awkwardly.
- Memory notes are used in every chat. Editing a note updates what the chat sees. Deleting a note takes it out.
- Timestamps use your local time.
- Rebuild an app or a website from a spec, a file, or a screenshot.
- About can check for a newer AIME. You pick Manual, Daily, Weekly, Monthly, or Never. Nothing downloads until you confirm. The file is checked, then installed for your user. The previous bundle is kept. If you are offline, AIME says there is no connection.

## Bigger next build

Planned. No dates.

- A full AI development platform: a rootless Podman sandbox for each job; toolchains for Python, Node, Rust, Go, C, C++, CMake, and Bash; local git, plus GitHub pull requests only, with a token scoped to that one repository; a loop that runs the tests and then fixes what failed.
- Homestead helper features.
- System diagnostics where AIME suggests `sudo` commands for you to run. AIME never gets root.
- A LAN web portal inside the Peers tab. You choose how to sign in: a PIN, a password, or a passkey.
- Device tools for Arduino, ESP32, and Flipper Zero.

## Principles

- **Offline first.** AIME is built to run on this computer, with local models, without a cloud account.
- **No root, ever.** AIME does not run as root and does not keep your password. If a step needs an administrator, your own desktop asks, and you approve or deny it.
- **Nothing is downloaded without a yes.** Models, voice files, and local tools wait until you agree.
- **Data stays local.** Chats, memory notes, jobs, and models stay on your computers.

## Report a bug

Open a GitHub Issue on this repository: <https://github.com/venuspcs/cyberdeck-os/issues>. The bug form is <https://github.com/venuspcs/cyberdeck-os/issues/new?template=bug_report.yml>. Include the AIME version from the About tab, or the `aime-v` tag you installed. Leave out tokens, pairing codes, and passwords.

A security hole goes in a private advisory, not a public issue: <https://github.com/venuspcs/cyberdeck-os/security/advisories/new>. That path is the one in [SECURITY.md](../../SECURITY.md).
