# AIME 3.0.0

Offline AI for your own Linux computers. Chat, write and run code, search your files and ZIM libraries, make images, and link machines so they share the work — without sending your data to the cloud.

Built on Debian/Linux. Free and open source.

## Downloads

- [AIME 3.0.0 release](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v3.0.0)
  - `AIME-3.0.0-x86_64.flatpak` (Intel/AMD)
  - `AIME-3.0.0-aarch64.flatpak` (ARM64 / Raspberry Pi)
  - `SHA256SUMS`

## Install

```bash
flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
sha256sum -c SHA256SUMS
flatpak install --user AIME-3.0.0-x86_64.flatpak   # or AIME-3.0.0-aarch64.flatpak
flatpak run io.github.venuspcs.AIME
```

Or use **About → Check for updates** inside AIME 2.0.3 or newer.

## What is in 3.0

- Local chat and coding jobs that write, run, and check real files
- Library: music, video, ebooks, ZIMs (full browser view), notes, offline maps
- Linked computers that share models and jobs (x86_64 and ARM64)
- Local image making and a browser agent that asks before each step
- Bots and a Team that plans, works, and reviews on your models
- Models you choose (Ollama and Hugging Face GGUFs); nothing is bundled

## Security

AIME never runs as root. Coding jobs are sandboxed with no network. LAN features stay on your network.
