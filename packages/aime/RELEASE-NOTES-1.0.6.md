# AIME 1.0.6 — draft release notes

Draft for the maintainer. This file is not a published GitHub Release. 1.0.6 is the first public release. 1.0.5 stays test-only and is not tagged or published.

## Install

Download `AIME-1.0.6-x86_64.flatpak` and install it with Flatpak. The steps are in `packages/aime/README.md`. Report a bug with the form linked from that file and from the About tab. Do not include a token, a pairing code, or a password.

## Fixes from the 1.0.5 test

- Local AI keeps Installed Models and the model database usable when the window is small. A splitter and minimum heights stop one pane from collapsing.
- The model database has a checkbox on each row. Download selected asks once and shows the total size.
- "Only models that fit this machine" hides models that do not fit, including ones that would have been labeled too big.
- Installed Tools is labeled, lists tools that do not fit this machine, and refreshes when a download or install finishes.
- The install log under the model database shows download progress, and the installed lists refresh when the download finishes.
- Installed tools can be uninstalled after a confirm.
- The Models tab can uninstall selected models after a confirm (Ollama remove, or a GGUF file that lives in the AIME data folder).
- Memory and jobs persist across an upgrade. They are stored in the user data directory, outside the app and the Flatpak install. A 1.0.5 file under `~/.local/share/aime` is copied on first launch when the new directory does not already have it.
- Memory can delete one question or clear all chat history, each after a confirm. Notes are kept when history is cleared.
- Home → Model starts on Auto and returns to Auto after a chat, task, or job ends.
- Settings → Eyes and hands turns on with **Meta+E** or the voice phrase **activate eyes**. The hotkey cannot be Meta+Space. Hands stay off until the existing confirm checkbox is used.
- Settings sections use a large chevron. The whole header row toggles the section, and the row highlights on hover.
- Multi-machine load balancing says "when two or more are paired".

## Custom themes

Settings → Look can create, name, save, and apply a theme (colors and fonts). It is stored in the config file and reloads on the next start. The Jarvis theme is still built in.

## Persistence

Chat transcript, memory notes, memory history, and jobs live under `$XDG_DATA_HOME/aime` (default `~/.local/share/aime`). Inside Flatpak that is the per-app data directory, which an upgrade does not replace.
