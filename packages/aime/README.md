# AIME

AIME is an offline AI coding agent. It runs on your computer, with free local models through Ollama, and it does not need a cloud account. Version 1.2.0 is the version of the app in this tree and the public download: [aime-v1.2.0](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v1.2.0). Security hardening release: fixes 5 privately reported security issues in the local API, approval dialog, agent sandbox, voice/JARVIS inputs and peer link. Thanks to Nathan (nathan-v) for responsible disclosure. Details will follow in security advisories. All users should update. The checksum is in that release's SHA256SUMS. Version 1.0.10 fixed the in-app updater `flatpak not found` error from 1.0.9. Version 1.0.9 is the public release before that. Version 1.0.6 is not a public release. Version 1.0.5 stays test-only.

What AIME is, which versions are public, and what is planned next: [Overview and roadmap](OVERVIEW.md).

A job can write and edit a project, run tests, and show its work in the window. You pick the model. AIME plans which installed model fits the task and the free RAM or VRAM, and it does not download a model until you confirm. Optional JARVIS Mode adds a voice you can turn on, on-request screen description, and mouse or keyboard actions that each ask first. None of that starts on its own.

The window talks to a user service on `127.0.0.1:8765`. The same port speaks a small OpenAI-compatible API for Open WebUI. Pairing with another AIME machine is off until you turn it on. AIME never gets root or sudo on its own host.

## Features

- Chat, projects, jobs, peers, Local AI tools, and an About tab.
- Per-project model choice, with an automatic router that checks free memory before a load.
- Job plan before each agent run: what fits, what would be downloaded, and a pause so you can go, download, exclude, or stop.
- Model database in Local AI tools: live search of the Ollama library and Hugging Face GGUF models, saved for offline use, filtered by task and by what fits this machine. Size, quant, and license are shown. Tick several models and confirm once; the confirm lists the total size. A download starts only after that.
- Installed models and installed tools stay visible when the window is small, refresh when a download finishes, and can be uninstalled after a confirm.
- Local AI tools you tick and accept, each checked against this machine. Services stay on `127.0.0.1`.
- Optional JARVIS Mode: the Jarvis theme, themes you create yourself, orb, mini window, captions, voice, screen vision, and approved input actions.
- Memory and jobs are stored in the user data folder (`$XDG_DATA_HOME/aime`, or `~/.local/share/aime` when that variable is unset). Inside Flatpak that folder is the per-app data directory, which an upgrade does not replace. Saved Memory notes are added to every chat. A save updates the next message. Clearing the notes drops them. 1.0.6 copies a 1.0.5 memory file, chat transcript, and jobs folder from `~/.local/share/aime` the first time it starts.
- Local AI tools: each section can be dragged taller or shorter. The heights are saved. Search runs again whenever you change the query, the size, the category, or the fits-this-machine box.
- Chat can rebuild an app or a website from a spec, a file, or a screenshot. Use **Rebuild from reference** on Home.
- About → Updates checks GitHub Releases for a newer `aime-v*` tag. If a Cyberdeck OS Flatpak remote is configured, that remote is used instead. Download starts only after you confirm. The check is sha256 or the Flatpak signature. Install is for your user. The previous bundle is kept. The schedule is Manual, Daily, Weekly, Monthly, or Never, and it stays across upgrades.
- Times in the job list, peer list, chat, and logs use this computer's time zone.
- Flatpak for other Linux desktops. Cyberdeck OS is not required.

The roadmap is [ROADMAP.md](ROADMAP.md). How the sandbox and the token work is [SECURITY.md](SECURITY.md).

## Install the Flatpak

The Flatpak is the install for a mainstream distro. It does not need Cyberdeck OS, its services, or Project NOMAD. NOMAD can still be installed beside it.

Tested in CI, headless, on Ubuntu 24.04, Fedora, and Arch. The same package manager map covers Debian, Linux Mint, Zorin, Pop!_OS, and openSUSE. A real desktop on those distros has not been part of that check.

1. Install Flatpak and add Flathub if you do not already have them.
2. Download `AIME-aime-v1.2.0-x86_64.flatpak` and `SHA256SUMS` from the [AIME 1.2.0 release](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v1.2.0).
3. Check the file, then install and start it:

```sh
sha256sum -c SHA256SUMS
flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
flatpak install --user AIME-aime-v1.2.0-x86_64.flatpak
flatpak run io.github.venuspcs.AIME
```

`sha256sum -c SHA256SUMS` checks the bundle against the release. 1.2.0 is a security hardening release. All users should update. 1.0.10 fixed the in-app updater `flatpak not found` error from 1.0.9.

This does not need root. Flatpak fetches the freedesktop runtime from Flathub when you do not already have it.

## Upgrade from 1.0.9, 1.0.8, 1.0.7, 1.0.6, or 1.0.2

Your chat, memory notes, jobs, and settings stay in the user data folder. The new bundle does not replace that folder. If an older AIME is still running, this release stops that copy and starts its own service. You do not have to run `flatpak kill` first. Pairing uses one code you type on both machines. Tick LAN access with no code yet and AIME generates one and shows it. The published download is the [1.2.0 bundle](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v1.2.0). The notes are in `RELEASE.md`. If About → Download and install on 1.0.9 stopped with `flatpak not found`, install this bundle from a terminal. 1.0.10 and later run Flatpak on the host, so Check for updates works from inside the Flatpak.

```sh
sha256sum -c SHA256SUMS
flatpak install --user AIME-aime-v1.2.0-x86_64.flatpak
```

Open AIME again. The About tab shows 1.2.0 once that bundle is installed. To go back, install the older bundle the same way: `flatpak install --user` on that file. About → Updates can also keep the previous bundle and roll back.

You can leave the schedule on Manual. Check now looks for a newer `aime-v*` release. It does not download until you confirm, and it says so when there is no connection.

Remove it with `flatpak uninstall --user io.github.venuspcs.AIME`.

## Report a bug

Use the AIME bug form: <https://github.com/venuspcs/cyberdeck-os/issues/new?template=aime_bug.yml>

Include the version from the About tab. Do not paste an API token, a pairing code, or a password. A security report goes in a private advisory instead: <https://github.com/venuspcs/cyberdeck-os/security/advisories/new>

## First launch

The first window offers **Set up this computer**. Each step asks for your password. The remember-password switch stays off unless you turn it on, and that password stays in memory only for the allowlisted helper. AIME does not run as root.

- Host helper and its polkit policy, copied onto the computer if they are missing.
- Compressed swap, only when the computer has no swap. The helper uses apt, dnf, pacman, or zypper for the distro's zram package, and a small fallback unit if that package is not available. Existing swap is left alone.
- Ollama, if it is not already installed. The service is kept on 127.0.0.1:11434.
- Firewall guidance for TCP 8766 and UDP 8767. AIME does not open those ports. Pairing stays off until you turn it on.

If pkexec is missing, the window names the package and does not pretend the setup ran:

- Debian, Ubuntu, Mint, Zorin, Pop!_OS: `sudo apt-get install -y polkitd pkexec`
- Fedora: `sudo dnf install -y polkit`
- Arch: `sudo pacman -S --needed polkit`
- openSUSE: `sudo zypper install -y polkit`

Cyberdeck OS does not include AIME. The live session and the installed desktop have a shortcut, **AIME - Offline AI Agent**, that opens the GitHub releases search for AIME. The address is `firstboot/aime-url`. A build shows up on that page only after a release is published. The notes for 1.2.0 are `RELEASE.md` in this folder. The 1.0.10 and 1.0.9 notes stay on their release tags. The 1.0.8 notes remain in `RELEASE-NOTES-1.0.8.md`. JARVIS Mode starts on. If you already turned it off, that choice stays. zram stays part of the OS. After you install the Flatpak yourself, setup sees that swap is already on and leaves it.

## Model router (`aime-agent/auto`, the default)
Discovers installed models (local Ollama, LAN peers, extra providers), tags capabilities, routes by task type (chat -> small fast model, coding -> best coder that fits, hard/failed -> escalate), and gates every pick on free RAM/VRAM (unloads the previous model first). Per-project `model` in `.aime/project.json` always wins. Capability table: `~/.config/aime/models.json`. `router.maxParamsB` caps model size per machine (e.g. 8 on a small machine; the shipped default is no cap).

## Writable job

A job in the `scratch` project is read-only unless you set the flag explicitly. Read-only mode also blocks `chmod`, `chown`, and the other metadata commands. To let the agent write `probe-results.txt`, post the job with `"readOnly": false`:

```sh
curl -s http://127.0.0.1:8765/api/jobs \
  -H "Authorization: Bearer $(cat "${XDG_RUNTIME_DIR}/aime/api-token")" \
  -H 'content-type: application/json' \
  -d '{"project":"scratch","task":"Write probe-results.txt","readOnly":false}'
```

A named project is writable by default. The chat window uses the selected project and does not send `readOnly`, so scratch stays read-only there.

## Before every agent job: the model plan
Streamed first as progress lines:
1. **Suggested downloads** (newer/better models for this task, *not installed*), each marked `would download ~N GB` and fits / doesn't fit for this machine and each LAN peer. Models that fit nowhere are only counted, not listed.
2. **Installed models I will use**: primary + escalation candidates, host/peer and the reason.
3. A pause (`plan.delaySec`, default 10 s) before starting. If a suggestion fits this machine, AIME waits for your reply instead.

Replies (send as the next chat message, or use the GUI buttons / `POST /api/jobs/:id/stop|decide`):
- `STOP` / `abort` / `cancel [id]` - cancel a pending or running job (kills the agent, unloads the model). Pressing the chat UI's stop button during the pre-start pause also cancels.
- `go` - run with installed models now. `download` / `download ok` / `download 2` / `download <model>` - pull that suggestion (progress streamed), then re-plan and start. **Nothing is ever downloaded without this reply** (`pullModel` refuses without it).
- `exclude llama3.2:3b` / `without qwen2.5-coder` - re-plan the pending job without those models (no pending job: applies to the next job). Persistent: `router.exclude` in `~/.config/aime/config.json` or `exclude` in a project's `.aime/project.json`.
- `status [id]` - reattach to a job (live progress, then the final answer).

## Catalog (`src/catalog.mjs`)
Bundled curated list `src/catalog.default.json` (task tags, sizes) < your `~/.config/aime/catalog.json` (same format; edit/add freely) < Ollama library, refreshed when online (cached 24 h in `~/.local/share/aime/catalog-online.json`, 2-3 s timeout). Offline: the plan says `offline: using installed models` and skips the check. Config: `catalog.{enabled,ttlHours,maxSuggestions,betterFactor,newDays}`.

## Long jobs
Jobs run in the daemon, not in the HTTP request: a dropped client never stops a job. Results are saved in the user data folder `jobs/` directory (`$XDG_DATA_HOME/aime/jobs`, default `~/.local/share/aime/jobs`). They survive restarts and upgrades; interrupted jobs are marked. A 1.0.5 jobs folder at `~/.local/share/aime/jobs` is copied in on first launch when the data folder is somewhere else. Chat UIs cut a reply after ~5 min (Open WebUI `AIOHTTP_CLIENT_TIMEOUT`, default 300), so the stream detaches cleanly at `streamWindowSec` (270) with the job ID; send `status <id>` to reattach. Every stream ends with `[DONE]`, even on error. LLM calls use a timeout-free HTTP client (Node's `fetch` aborts after 300 s without headers, which is what crashed the daemon on the first long audit); the process also survives stray rejections.

## Safety
- Small models (< 14B) get no subagent tools (`subagentMinParamsB`).
- System/security tasks run in dsh's `read-only` permission preset, with `sudo/su/pkexec/doas` shimmed to fail and no display/askpass env, so no password prompts ever appear.

## Desktop app (native, no browser)
`desktop/aime_gui.py` (PyQt6 from Debian's `python3-pyqt6`, ~200 MB RSS, offline). Install for your user, no sudo: `bash desktop/install.sh` (copies to `~/.local/opt/aime`, installs the icons, `io.github.venuspcs.AIME.desktop` (app menu: AIME) and the hardened user service). It starts `aime.service` if it is down.
Tabs: Chat (live streamed progress, model plan bar with Go / Download / Exclude / STOP / Status, project + model pickers incl. auto), Projects (open/create, per-project model, run-on, excludes), Jobs (status, reattach, cancel, details), Peers, Settings (plan pause, catalog check, size cap, free-RAM margin, excludes, stream window, service start/restart/log, dependency check).
**Focus policy:** the window never raises itself, is never always-on-top, and polling never opens a dialog. Only an explicit user action (tray click, app-menu launch while it is already running, "Review") shows it; a second launch just reveals the existing window (single instance). `--minimized` starts it minimized. Root approvals arrive as a desktop notification plus a banner in the window. The chat transcript is saved to the user data folder (`gui-state.json` under `$XDG_DATA_HOME/aime`, which is `~/.local/share/aime` when that variable is unset, and the Flatpak per-app data directory inside a Flatpak). Reopening during a job reattaches to it instead of showing a blank chat. An upgrade keeps that file.
Icon: `assets/aime-icon-source.jpg` -> `assets/make-icons.py` -> `assets/icons/hicolor/*/apps/io.github.venuspcs.AIME.png` (16-32 px use a brain-only tile).

## Security policy: no root, ever
AIME in any form (daemon, GUI, agents, Flatpak, installer) never holds or silently gains root.
- `aime.service` is a **user** service with `NoNewPrivileges=yes`, `RestrictSUIDSGID=yes`: sudo/pkexec/setuid cannot work from the daemon or any agent it spawns (verified: `sudo` and `pkexec` refuse to run under those flags). There is no sudoers file and no setuid file for AIME. `sudo -k` runs before each job so no cached credential is ever used; `SUDO_ASKPASS`, `DISPLAY`, `DBUS_SESSION_BUS_ADDRESS` are removed from the agent environment.
- Agents' `sudo/pkexec/su/doas/sudoedit` are shims that only **file a request** (`/api/root-requests`) and exit 126. The daemon never executes it.
- The desktop app shows the exact command; only after you click Approve does the **app** run that single command through an interactive `pkexec` prompt (polkit `auth_admin`, password asked every time, nothing kept). One `pkexec` call site in the code; `su/doas/sudoedit` and requests with extra options can only be denied. Chat and the coding agent never use a remembered password.
- **Remember administrator password** is off by default. If you turn it on in Settings, AIME may keep a password you type in *process memory only* (never in `config.json`, never in a file, never logged, never sent over the network) for 1, 5, or 15 minutes, or until the current install/update/repair job finishes. It is used only to run `/usr/libexec/aime/aime-priv` for allowlisted install, update, or repair steps. A **Forget password** button, turning the option off, the timer, AIME exiting or crashing, or a reboot wipes it. Every other root action still asks for the password. If that helper is not installed, the stored password is not used. This is not general sudo and is not a NOPASSWD sudoers entry.
- Cyberdeck OS does not install AIME, the helper, or the policy. Its desktop shortcut only opens the download page. **Set up this computer** copies the helper and the policy onto any distro, including Cyberdeck OS, and asks for your password. `host/install-aime-priv.sh` does that one step by itself. There is no sudoers rule.
- The **Local AI** tab lists free local tools that can run on this machine (models, Voicebox, YuE2, Cline, FreeVideo app, Hermes local). Nothing is installed until you tick it, read the license, and accept. Services are bound to 127.0.0.1. MiniMax H3 weights, Tailscale, and Hermes Web Access are not offered or downloaded.
- The dependency installer API only accepts steps from `/api/deps`, and refuses any step that needs root (`needsRoot`); the app offers those through the same approval dialog.
- System/security tasks run in dsh's `read-only` preset. Small models get no subagent tools.
- `npm test` enforces all of this (`test/privileges.test.mjs`, smoke checks).

## JARVIS Mode (optional, off by default)

Settings → **Enable JARVIS Mode**. One master switch; every feature below also has its own toggle. Switch it on or off at runtime, the choice is saved in `config.json` (`jarvis.*`).
**Off means off:** the `desktop/jarvis` package is not even imported, there are no timers, extra windows, microphone or screen processes, and the normal tabbed window is shown.

**Phase 1 - Look** (`desktop/jarvis/`)
- HUD theme: near-black surfaces, cyan accents, pixel headings (VT323, SIL OFL, bundled in `assets/fonts`), clean sans body text. High-contrast variant, visible focus ring, full keyboard use (Ctrl+1..7 pages, F6 mini window, Esc hides it). Settings → Look → New theme saves a named palette and fonts in the config file. Jarvis stays in the list. The choice is still there after a restart.
- Glowing dot-matrix 3D orb (`orb.py`, plain QPainter, no GL) with idle / thinking / speaking / listening states, a `rings` style, adjustable size, reduced-motion mode (static). It only animates while visible and not minimised.
- Mini window (`mini.py`): small frameless floating window with orb, live transcript and mic / speaker / settings / quit icons. Never shown by itself, never takes focus, **not** always-on-top unless you opt in.
- Two-pane main window: Home (chat), Projects, Jobs, Models, Peers, Memory (local notes file), Settings. Saved notes are part of every chat. You do not paste them in.
- Captions (`captions.py`): subtitles of everything AIME says (status lines and code are skipped), click-through and never focused; size, position and contrast are adjustable; they switch on automatically while AIME's voice is muted.
- The browser GUI at `http://<host>:8765/` and `openwebui/custom.css` use the same palette. `openwebui/apply-theme.sh` applies the Open WebUI theme with a backup (needs docker access; AIME never runs it for you because AIME never uses root/docker-group power).

**Phase 2 - Voice** (`desktop/jarvis/voice/`, off until you turn it on)
- Settings -> Voice -> **Voice**. The first time, a dialog lists exactly what will be downloaded (about 450 MB: a private Python environment, whisper tiny/base models, one Piper voice) and installs it for your user only under `~/.local/share/aime` after you click **Download and install**. Nothing needs root and nothing is sent anywhere: speech-to-text (whisper.cpp) and text-to-speech (Piper) run on this computer.
- Voice off = no worker process and the microphone is never opened. The microphone is open only while you are talking to AIME (push-to-talk), while the optional wake word is on, or while AIME speaks with barge-in on. A red **MIC LIVE** marker shows whenever it is open (main window and mini window).
- Push-to-talk: global hotkey (default Meta+Space, one hand; any single key such as F9 or a combo can be set in Settings). On KDE Wayland a tiny KWin script owns the key and calls AIME over the session D-Bus; KWin reports key presses only, so the key starts listening and listening stops on its own after you pause. Other desktops: the hotkey works while an AIME window is focused, and the mic buttons always work. A second hotkey (default Ctrl+Alt+T) opens a small text box to type to AIME.
- Eyes and hands: Settings → Eyes and hands. The activation hotkey defaults to **Meta+E** (it cannot be Meta+Space, the talk key). The voice phrase defaults to **activate eyes**. That turns screen vision on. Mouse and keyboard control stays off until you tick it and confirm.
- Optional offline wake word (off by default), default **"AIME"** said as "Amy" ("Amy, what is the weather?" in one breath works). It is spotted locally by whisper-tiny on voice-activity segments, with openWakeWord/Silero VAD as the gate. There is no custom trained "Amy" openWakeWord model, so a keyword-spotting fallback is used.
- Barge-in: start talking while AIME speaks and it stops and listens. AIME knows exactly what it is playing, learns how loud and how late that comes back through your microphone, and only reacts to speech clearly louder than its own echo. A headset works best.
- Speech output skips code blocks, status lines and markdown, and says "Amy" for AIME. Voice, speed, volume, microphone and the speech model are in Settings. Muted voice turns captions on automatically.
- Test with real audio and no sound: `python3 test/voice_loopback_test.py` uses a PipeWire null sink as both speaker and microphone (skips without PipeWire).

**Phase 3 - Eyes and hands** (`desktop/jarvis/eyes/`, both off until you turn them on)
- **Screen vision on request.** Settings -> Eyes and hands -> *Screen vision*, or press **Meta+E**, or say **activate eyes**. Then say or type "look at my screen", "what is on my screen?", "describe this window" or press the eye button. AIME takes one screenshot with the desktop's own tool (spectacle, grim, gnome-screenshot or ImageMagick), a small local vision model answers through Ollama, and the picture is deleted right away (it lives in a private folder, files 0600; "keep screenshots" is an opt-in). Nothing leaves this computer. A red **LOOKING AT SCREEN** marker shows while it happens and the orb shows *thinking*.
- **Region select.** Choose *Whole screen*, *Active window*, *Ask me each time* (a full-screen picture appears; drag a rectangle, Esc cancels) or a *Saved region* (set with "Choose region now").
- **Model plan with consent.** If no vision-capable model is installed, AIME posts a plan in the chat (like the job plan): small models only (moondream ~1.7 GB, qwen2.5vl:3b ~3.2 GB, gemma3:4b ~3.3 GB). Tested: moondream works but is weak at screens (it can invent names and repeat itself); qwen2.5vl:3b is the better pick for reading on-screen text, whether they fit in free RAM, and waits. **Nothing is downloaded until you reply `download`** (or `download <name>`; `skip` declines). The model is loaded for one question and unloaded right after (`keep_alive: 0`); if memory is short it politely refuses instead of loading. Ollama address: `jarvis.vision.ollama`, `AIME_OLLAMA_URL` or `OLLAMA_HOST` (default `http://127.0.0.1:11434`).
- **Mouse and keyboard control (off by default).** Turning it on shows a confirmation. Then, in the chat: `do: click 400,300`, `do: double click 400,300`, `do: right click 400,300`, `do: move 400,300`, `do: type hello`, `do: press ctrl+s`, `do: scroll down 3`. **Every action** opens an approval window naming exactly what will happen; *Deny* is the default (Esc, closing, or 60 s of silence also deny), *Approve once* is disabled for a moment so a stray Enter cannot approve, and there is no "always allow". Actions run as you (never root; AIME refuses if started as root, and never uses a shell) and are logged to `~/.local/share/aime/control.log` (typed text by length only). A **CONTROL ENABLED** marker shows while it is on.
- Input tool: `ydotool` if its per-user daemon is running (works in every window, native Wayland included), else `xdotool` (X11 and XWayland apps only). With neither, control reports that it cannot act. AIME never installs anything or uses root itself. To enable Wayland control, run `scripts/setup-wayland-control.sh` yourself: one `pkexec` password prompt installs the `ydotool` package and a udev rule that gives `/dev/uinput` to the logged-in desktop user (uaccess, no group changes); a second step, without a password, starts a per-user `ydotoold` whose socket only you can use. Both steps have an undo (`--remove-root`, `--remove`). Note that this lets programs running as you create virtual input devices; AIME still asks before every action.

Spoken name: AIME is pronounced "Amy" (/ˈeɪmi/); speech output rewrites AIME to Amy (`jarvis/text.py`).

## Tests
`npm test` (unit tests + a two-node smoke test with mock Ollamas, incl. plan, consent, STOP and exclude over streaming `/v1`).
