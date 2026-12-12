AIME 2.0.3. The first public AIME 2.0 release. AIME can now run coding jobs straight from chat, checks its own work before it calls a job done, and links computers so they share models. All 1.x users can update.

## What's new in 2.0 (compared with 1.2.0 and 1.0.10)

### Coding jobs from chat
- Ask for an app or a script in chat and AIME starts a coding job that writes real files in the project folder.
- Reply to a job and the reply continues that job on the coding model, instead of starting over.
- The project folder path is given to the agent at the top of every job, so files land where you expect.
- AIME refuses "TASK COMPLETE" when no file was written, and asks the model to try once more.
- Multi-agent tools are off. One agent works on one job at a time.
- A job that makes no progress for 5 minutes, or hits the same error twice, stops with a clear message instead of hanging.

### AIME checks its own work (new in 2.0.3)
- A job is not marked done until AIME has seen the program run without errors.
- Hardcoded results (for example a weather script that always prints "25°C, Clear"), placeholder text such as YOUR_API_KEY, and config files that their program cannot parse are flagged. The model gets one round to fix them; if the problems remain, the job fails and says why.
- The "Tests and lint" step only passes when that check passed. It no longer asks a small model to say "passed".
- Models of 4B or less get a warning that results may be shallow.

### Models and memory
- A model already loaded in Ollama is never refused by the memory guard in the middle of a job (fixed in 2.0.3). Requests keep the same keep-alive between steps, so the model stays loaded.
- When the last model in a job fails, AIME really runs a fallback: the same model on a paired computer, or a smaller model that fits this one.
- NVIDIA GPUs are detected without nvidia-smi.
- qwen3:14b is preferred for coding when it fits.
- Hugging Face and Flathub search fixed. Local AI has a tool search box.

### Linked computers
- Paired computers hand a model request to the peer that has the model, instead of failing with 403.
- Chat streams can run for up to 15 minutes.

### Desktop app
- A Bots tab replaces the X tab.
- Theme presets and a new sidebar order.
- Memory and Projects pages use the full window width.
- AIME opens to About the first time after an update, with a Donations box.
- Empty placeholder folders with names like {app}, left in AIME-Projects by older versions, are removed on start (2.0.3). Folders with anything in them are never touched.

## Install

1. Install Flatpak, then add Flathub if it is not there yet:
   `flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo`
2. Download `AIME-aime-v2.0.3-x86_64.flatpak` and `SHA256SUMS` from this release.
3. Check the download: `sha256sum -c SHA256SUMS`
4. Install it: `flatpak install --user AIME-aime-v2.0.3-x86_64.flatpak`
5. Open **AIME** from your app menu, or run `flatpak run io.github.venuspcs.AIME`.

## Upgrade from 1.0.10 or 1.2.0

Chat, memory, jobs and settings stay on this computer.

- In the app: About → Check for updates, then confirm. 1.0.10 and newer update from inside the Flatpak.
- Or from a terminal: `sha256sum -c SHA256SUMS`, then `flatpak install --user AIME-aime-v2.0.3-x86_64.flatpak`.

If you have 1.0.9 or older, install this bundle once from a terminal. Open AIME. The About tab shows 2.0.3.

Upgrade every paired computer when you can.

Remove it with `flatpak uninstall --user io.github.venuspcs.AIME`.

## Security

- AIME never runs as root. The update installs with Flatpak for your user. It does not use sudo.
- The coding agent runs in a sandbox with no network and no access to the host.
