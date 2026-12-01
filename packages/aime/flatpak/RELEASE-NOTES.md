# AIME Beta 2 (unreleased) — Local AI tools

**Not a release.** This build is for testing on Cyberdeck OS. Do not treat it as a published update.

- New **Local AI** tab: AIME looks at this machine’s GPU, VRAM, RAM, CPU, and free disk, then lists free local tools (including the open-source alternatives from the video) that can run here. You tick what you want, read each license, and accept before anything is downloaded. Pins use published SHA256 where we have them. Installs are per-user. Every service is bound to 127.0.0.1.
- MiniMax H3 weights are **not** downloaded (the Community License does not allow use in the United States). Tailscale and Hermes Web Access are not offered. Voicebox, when offered, is the CUDA server tarball on NVIDIA machines only, bound to 127.0.0.1, with Piper remaining AIME’s default voice.
- New **Local AI** tab shows a green check and the word Installed when `installed.json` matches a file or a local Ollama model. The checkbox stays off. Reinstall and Update are labeled buttons, not color alone.
- Install progress is also written to `~/.var/app/io.github.venuspcs.AIME/data/aime/logs/install.log` inside the Flatpak (one older file is kept). One tool failing does not cancel the rest of the batch.

---

# AIME 0.1.0 Beta 1 — For testing only

**Beta - For testing only.** Expect bugs. Don't rely on it for important work yet, and back up your projects.

AIME is an offline AI coding agent that runs on your own computer with free local models through Ollama. It also has an optional voice assistant ("JARVIS Mode"): say "Amy" (AIME is pronounced Amy) or press the talk key, and she answers out loud.

## Install

1. Install Flatpak and add Flathub (most Linux desktops already have both):
   `flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo`
2. Download `AIME-aime-v0.1.0-beta1-x86_64.flatpak` from this release.
3. Install it: `flatpak install --user AIME-aime-v0.1.0-beta1-x86_64.flatpak`
   (Flatpak pulls the freedesktop 25.08 runtime from Flathub if you don't have it.)
4. Start **AIME** from your app menu, or run `flatpak run io.github.venuspcs.AIME`.
5. AIME needs [Ollama](https://ollama.com) on the same computer for its models. It suggests models and downloads nothing until you say so.

Remove it with `flatpak uninstall io.github.venuspcs.AIME`.

## Security

- AIME never runs as root and has no stored root access.
- Any action that needs sudo/root always asks for your password, every time, through your desktop's own password prompt (polkit). AIME only files the request; you approve or deny it.
- Mouse/keyboard control and screen vision are off by default. Every control action needs your approval.
- Voice is off by default. The microphone is only open while you talk, or while the wake word is turned on.

## Voice (optional)

Settings → JARVIS Mode → Voice. The first time, AIME asks before downloading the speech components (about 300 MB, no root).
- Talk key: **Meta+Space** by default (one hand). Pick any key or combo in Settings → Voice.
- Wake word: say "Amy" or "Hello Amy, are you there?"
- Stop her: Esc, the ⏹ button, the talk key again, or say "stop".

## Known issues

- Tested on KDE Plasma 6 (Wayland) only. The mini window's always-on-top and the global talk key need KDE. On other desktops, use the buttons.
- A very loud or noisy microphone makes voice unreliable. Turn the mic input down in your sound settings if she keeps missing what you say.
- x86_64 only.
