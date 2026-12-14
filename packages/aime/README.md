# AIME

AIME is an offline AI coding agent. It runs on your computer, with free local models through Ollama, and it does not need a cloud account. Version 3.0.0 is the version of the app in this tree and the public download: [aime-v3.0.0](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v3.0.0). AIME 3.0 adds a Library with full ZIM browsing, offline maps, local image making, bots and Team, and ARM64 Flatpaks (including Raspberry Pi), on top of the 2.0 coding jobs and linked computers. Version 2.0.3 was the first public AIME 2.0 release before it. The checksum is in that release's SHA256SUMS.

What AIME is, which versions are public, and what is planned next: [Overview and roadmap](OVERVIEW.md).

A job can write and edit a project, run tests, and show its work in the window. You pick the model. AIME plans which installed model fits the task and the free RAM or VRAM, and it does not download a model until you confirm. Optional JARVIS Mode adds a voice you can turn on, on-request screen description, and mouse or keyboard actions that each ask first. None of that starts on its own.

The window talks to a user service on `127.0.0.1:8765`. The same port speaks a small OpenAI-compatible API for Open WebUI. Pairing with another AIME machine is off until you turn it on. AIME never gets root or sudo on its own host.

## Features

- Chat, projects, jobs, peers, Local AI tools, Library, Bots / Team, and an About tab.
- Per-project model choice, with an automatic router that checks free memory before a load.
- Job plan before each agent run: what fits, what would be downloaded, and a pause so you can go, download, exclude, or stop.
- Coding jobs from chat that write real files, run them, and check the result before the job is marked done.
- Library: search music, video, ebooks, notes and ZIM encyclopedias; open a full ZIM in your browser from a small offline server on this computer.
- Offline maps: cut a region from a world map and view it in AIME.
- Local image making with a Stable Diffusion engine you download in the app (x86_64).
- Bots for everyday tasks, plus a Team that plans a job, works the steps, and reviews the answer on your own models.
- Linked computers on x86_64 and ARM64 (including Raspberry Pi) that share models and can hand jobs to the peer that fits best.
- Model database in Local AI tools: live search of the Ollama library and Hugging Face GGUF models, saved for offline use, filtered by task and by what fits this machine. Size, quant, and license are shown. Tick several models and confirm once; the confirm lists the total size. A download starts only after that. An Unfiltered filter helps you find uncensored options when you want them.
- Installed models and installed tools stay visible when the window is small, refresh when a download finishes, and can be uninstalled after a confirm.
- Local AI tools you tick and accept, each checked against this machine. Services stay on `127.0.0.1`.
- Optional JARVIS Mode: the Jarvis theme, themes you create yourself, orb, mini window, captions, voice, screen vision, and approved input actions.
- Memory and jobs are stored in the user data folder (`$XDG_DATA_HOME/aime`, or `~/.local/share/aime` when that variable is unset). Inside Flatpak that folder is the per-app data directory, which an upgrade does not replace. Saved Memory notes are added to every chat. A save updates the next message. Clearing the notes drops them.
- Chat can rebuild an app or a website from a spec, a file, or a screenshot. Use **Rebuild from reference** on Home.
- About → Updates checks GitHub Releases for a newer `aime-v*` tag and picks the Flatpak that matches this CPU. Download starts only after you confirm. The check is sha256 or the Flatpak signature. Install is for your user. The previous bundle is kept. The schedule is Manual, Daily, Weekly, Monthly, or Never, and it stays across upgrades.
- Times in the job list, peer list, chat, and logs use this computer's time zone.
- Flatpak for other Linux desktops (x86_64 and aarch64). Cyberdeck OS is not required.

The roadmap is [ROADMAP.md](ROADMAP.md). How the sandbox and the token work is [SECURITY.md](SECURITY.md). Release notes for this tree are in [RELEASE.md](RELEASE.md).

## Install the Flatpak

The Flatpak is the install for a mainstream distro. It does not need Cyberdeck OS, its services, or Project NOMAD. NOMAD can still be installed beside it.

Tested on Ubuntu-class x86_64 desktops, an NVIDIA workstation, and a Raspberry Pi 5 (aarch64). The same package manager map covers Debian, Linux Mint, Zorin, Pop!_OS, Fedora, Arch, and openSUSE.

1. Install Flatpak and add Flathub if you do not already have them.
2. Download the Flatpak for your CPU and `SHA256SUMS` from the [AIME 3.0.0 release](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v3.0.0):
   - `AIME-3.0.0-x86_64.flatpak` (Intel/AMD PCs)
   - `AIME-3.0.0-aarch64.flatpak` (ARM64 / Raspberry Pi)
3. Check the file, then install and start it:

```sh
sha256sum -c SHA256SUMS
flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
flatpak install --user AIME-3.0.0-x86_64.flatpak   # or AIME-3.0.0-aarch64.flatpak
flatpak run io.github.venuspcs.AIME
```

`sha256sum -c SHA256SUMS` checks the bundle against the release. This does not need root. Flatpak fetches the freedesktop runtime from Flathub when you do not already have it.

## Upgrade from 2.0.3, 1.2.0, or earlier

Your chat, memory notes, jobs, and settings stay in the user data folder. The new bundle does not replace that folder. If an older AIME is still running, this release stops that copy and starts its own service. You do not have to run `flatpak kill` first. Pairing uses one code you type on both machines. Tick LAN access with no code yet and AIME generates one and shows it. The published download is the [3.0.0 bundle](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v3.0.0). The notes are in `RELEASE.md`.

```sh
sha256sum -c SHA256SUMS
flatpak install --user AIME-3.0.0-x86_64.flatpak   # or AIME-3.0.0-aarch64.flatpak
```

Open AIME again. The About tab shows 3.0.0 once that bundle is installed. To go back, install the older bundle the same way: `flatpak install --user` on that file. About → Updates can also keep the previous bundle and roll back. From 2.0.3 or newer you can also use **About → Check for updates**.

## Build from this tree

Maintainers build the Flatpak with `flatpak-builder` from `packages/aime/flatpak/io.github.venuspcs.AIME.yml`. The app id is `io.github.venuspcs.AIME`. Public downloads are the release assets, not a nightly from this repo.

## License

GPL-3.0-or-later. See the project license files.
