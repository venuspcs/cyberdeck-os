# AIME Roadmap: 1.0.5 - 1.1.0

Each release fixes bugs found in the prior version before adding new features.

## 1.0.5 - Test only
Not a public release. It stays test-only and is not tagged or published.
- Fix bugs and issues found in 1.0.4, including the three failing tests (GPU memory check on AMD, GUI tab count and orb timer, privileged-package symlink check).
- Security pass: API token and session handling, jobs API, and application file-access scope.
- Remove any private data from the repository.
- Model Database: discover and download user-selected models from the Ollama library and Hugging Face (GGUF), filtered by what fits each machine; one-click pull with confirm, cached for offline use.

## 1.0.6 - First public release
- Fix the 1.0.5 test notes: Local AI layout, batch download with a size confirm, hide models that do not fit, live install progress, uninstall for tools and models, memory and jobs kept across upgrades, Home model returns to Auto, Eyes and Hands activation, larger settings sections, and the load-balancing wording.
- User-definable custom themes, with the Jarvis theme still built in.
- Install instructions, a bug-reporting path, and draft release notes for this first public release.

## 1.0.7 - Build from a reference, and in-app updates
- Fixes from the 1.0.6 test: Local AI sections resize vertically and keep their heights, model search runs again when the query or filters change, category and fit filters match the rows, the license line stays on one line, saved memory is used in every chat, and times use this computer's time zone.
- Stronger coding: rebuild an application or website from a reference, screenshot, or spec.
- About tab Update: Check now, and a schedule (Manual, Daily, Weekly, Monthly, or Never) that stays across upgrades. A Cyberdeck OS Flatpak remote is used when it is present. Otherwise GitHub Releases. Download only after confirm. Check the sha256 or the Flatpak signature. Install for this user. Keep the previous bundle. Say so when there is no connection.

## 1.0.8 - Hardware interface and Right to Repair
- Interface with GPIO, serial (COM), and USB devices for debugging, analysis, and hardware-level code.
- Hardware access is an opt-in permission the user enables; the app never requires root on its own host.
- Right to Repair: when testing or repairing a connected device the user owns, AIME may use whatever access that device needs, including root on that connected device, so the owner can fix, debug, or repurpose their own hardware. Scope is limited to the connected target the user names.

## 1.0.9 - Security testing
- Opt-in penetration-testing module, off by default.
- Runs only against targets the user has listed as their own.
- Prompts before each scan or action, and logs everything.
- Never requires root on its own host.

## 1.1.0 - Stable
- Fix all remaining bugs and security issues.
- Full independent-style security audit gates the Stable release.
