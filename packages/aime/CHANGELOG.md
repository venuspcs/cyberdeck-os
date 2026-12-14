# AIME changelog

## 3.0.0 (2026-12-14)

AIME 3.0. Offline AI for your own Linux computers: local chat and coding, Library with full ZIM browsing, linked computers on x86_64 and ARM64, offline maps, local images, bots and Team. Flatpaks: `AIME-3.0.0-x86_64.flatpak` and `AIME-3.0.0-aarch64.flatpak`.

#### Library and ZIMs
- Search music, videos, ebooks, notes and ZIM encyclopedias in one Library tab.
- Open a whole ZIM in your browser from a small offline server on this computer.
- Download new ZIMs from the Kiwix catalog when you want them.

#### Linked computers (x86_64 and ARM64)
- Pair AIME on more than one machine, including Raspberry Pi.
- Peers share models and can hand jobs to the peer that fits best.
- Dual-arch release assets; About → Updates picks the Flatpak that matches this CPU.

#### Maps, images, bots and Team
- Cut a region from an offline world map and view it in AIME.
- Make images with a local Stable Diffusion engine you download in the app (x86_64).
- Starter bots for everyday tasks.
- A Team that plans a job, works the steps, and reviews the answer on your own models.

#### Models
- No model is bundled. Install what fits from Local AI (Ollama library and Hugging Face GGUFs).
- An Unfiltered filter helps you find uncensored options when you want them.


## 2.0.3 (2026-12-12)

AIME 2.0.3. The first public AIME 2.0 release. AIME can now run coding jobs straight from chat, checks its own work before it calls a job done, and links computers so they share models. All 1.x users can update.

#### What's new in 2.0 (compared with 1.2.0 and 1.0.10)

#### Coding jobs from chat
- Ask for an app or a script in chat and AIME starts a coding job that writes real files in the project folder.
- Reply to a job and the reply continues that job on the coding model, instead of starting over.
- The project folder path is given to the agent at the top of every job, so files land where you expect.
- AIME refuses "TASK COMPLETE" when no file was written, and asks the model to try once more.
- Multi-agent tools are off. One agent works on one job at a time.
- A job that makes no progress for 5 minutes, or hits the same error twice, stops with a clear message instead of hanging.

#### AIME checks its own work (new in 2.0.3)
- A job is not marked done until AIME has seen the program run without errors.
- Hardcoded results (for example a weather script that always prints "25°C, Clear"), placeholder text such as YOUR_API_KEY, and config files that their program cannot parse are flagged. The model gets one round to fix them; if the problems remain, the job fails and says why.
- The "Tests and lint" step only passes when that check passed. It no longer asks a small model to say "passed".
- Models of 4B or less get a warning that results may be shallow.

#### Models and memory
- A model already loaded in Ollama is never refused by the memory guard in the middle of a job (fixed in 2.0.3). Requests keep the same keep-alive between steps, so the model stays loaded.
- When the last model in a job fails, AIME really runs a fallback: the same model on a paired computer, or a smaller model that fits this one.
- NVIDIA GPUs are detected without nvidia-smi.
- qwen3:14b is preferred for coding when it fits.
- Hugging Face and Flathub search fixed. Local AI has a tool search box.

#### Linked computers
- Paired computers hand a model request to the peer that has the model, instead of failing with 403.
- Chat streams can run for up to 15 minutes.

#### Desktop app
- A Bots tab replaces the X tab.
- Theme presets and a new sidebar order.
- Memory and Projects pages use the full window width.
- AIME opens to About the first time after an update, with a Donations box.
- Empty placeholder folders with names like {app}, left in AIME-Projects by older versions, are removed on start (2.0.3). Folders with anything in them are never touched.

## 1.2.0

Security hardening release: fixes 5 privately reported security issues in the local API, approval dialog, agent sandbox, voice/JARVIS inputs and peer link. Thanks to Nathan ([nathan-v](https://github.com/nathan-v)) for responsible disclosure. Details will follow in security advisories. All users should update.

1.2.0 still pairs with 1.0.x peers. Upgrade both when you can.

## 1.0.10

- About → Download and install now runs Flatpak on the host, so the update works from inside the AIME Flatpak. The downloaded bundle is passed as a path the host can see. After a successful install or rollback, AIME tells you to restart.
- Ticking Check 3rd Party Sources immediately searches the MCP Registry and Flathub in the background and refreshes the Tools table. A status line says when it is searching, what it found, or why it failed. A Search 3rd party sources button next to Refresh hardware runs the search again. Unticking hides those rows. Recommended tools stay first.

## 1.0.9

- Chat on Auto uses a small model that does not hide a long thinking step, and it stays loaded. A reply that is only thinking, or that fails, names the model and the reason. "do it", "please do", and "go ahead" start a job that is waiting, or the build the last reply offered. A build request writes its job file right away. An 800M model is counted as 0.8B.
- Test and Save on the Add peer dialog, and Test on a saved peer, check the address in the background. The window stays usable. The buttons are off and the page says Testing until the check finishes.
- The Tools section no longer has a Find models button. Model search stays in the Model database section.
- Local AI shows Installed Models, then the model database, then Installed Tools, then Tools. Tools that are already installed stay in Installed Tools unless Show installed is on.
- Check 3rd Party Sources is off until you tick it, and that choice is remembered. Only then does AIME search the MCP Registry and Flathub. Recommended tools stay first. Nothing is installed until you review the command, and API keys are not written to the install log. The last search is kept for offline use.
- Asking Jarvis to open a page still works after Jarvis is already on.
- The Local AI tables let you drag the edge of a column to resize it. Model, Tool, or What it does fills the leftover space. The widths are remembered, and double-clicking a divider fits that column.
- The model database leaves out models that are already installed. Show installed, off unless you tick it, lists them with Installed in the This machine column and the checkbox off. The count matches the rows on screen.
- Voicebox and Chatterbox write a run script for NVIDIA, AMD, or CPU instead of crashing. Piper English voice is marked installed only after the voice files are on disk. A tool that does not finish installing is not marked installed.
- A connection that drops (including a reset) is shown as Not answering, so the address can still be saved after you confirm. It is not treated as a wrong pairing code.
- One missed check does not remove a peer. It stays for 30 seconds after it was last seen. A wrong pairing code, or the same name as this computer, still removes it at once.
- A network scan only lists other machines. It does not mark them connected, and it does not warn that two machines share a name or that a machine moved. Those happen only after a successful pairing check. A scan ignores this computer's own addresses, so scanning alone never says both machines have the same name.
- A computer that fails the pairing handshake too many times is blocked for 10 minutes, then it can try again. A successful handshake clears that block. Typing the pairing code again clears every block. The Peers page names the address and how many minutes are left.
- Add peer checks the address before it saves. This computer's own addresses, loopback, addresses that are not on the local network, and bad ports are refused. AIME then tries the address and says whether it connected, whether nothing answered, or whether the pairing code does not match. An address that does not answer can still be saved, after you confirm.
- Each saved peer shows Connected, Not answering, Code mismatch, or Locked out. Each one has Test and Remove.
- If a saved peer answers from a new address, AIME asks before it changes the saved address.
- A machine with no name uses this computer's hostname. If the other machine uses the same name, AIME says so and tells you to rename one in Settings.

## 1.0.8

- Pairing accepts a code typed on both machines. Ticking LAN access with no code generates one and shows it. The peer port listens once that code is set, and only an added address is allowed to use it.
- After an upgrade, a leftover AIME that still holds port 8765 and answers 401 is stopped, and the new service is started. Only an AIME server or another AIME Flatpak instance is signaled.
- JARVIS Mode starts on. A computer where it was turned off stays off.
- HTTP errors in the window show the server's message.

## 1.0.7

Draft. Not a public release until the draft on GitHub is published. The last public release is 1.0.2. 1.0.6 is not a public release.

- Each Local AI list has its own drag handle: Installed Models, Installed Tools, the tools table, Model database results, and the install log. The height is saved. Jobs, peers, projects, the service log, and the X lists use the same handle.
- Model search runs again when the query, size, category, or fits-this-machine setting changes. The code category matches code models. The list shows how many models matched. The license line stays on one line.
- Saved Memory notes are added to every chat. Saving updates the next message. Deleting the notes removes them.
- Job times, peer last seen, chat times, and logs use this computer's time zone.
- Home can rebuild an app or a website from a spec, a file, or a screenshot.
- About has Check now and a schedule: Manual, Daily, Weekly, Monthly, or Never. The schedule stays across upgrades. A Cyberdeck OS Flatpak remote is used when one is configured. Otherwise GitHub Releases. Download starts after you confirm. The sha256 or the Flatpak signature is checked. Install is for this user. The previous bundle is kept. Offline checks say there is no connection.

## 1.0.6

Not a public release. Custom themes, and chat, memory, and jobs kept across an upgrade from the 1.0.5 test.

## 1.0.2

The last public release. The talk key calls the host qdbus6 directly.
