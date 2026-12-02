# AIME Roadmap: 1.0.5 - 1.1.0

Each release fixes bugs found in the prior version before adding new features.

## 1.0.5 - Public release
- Fix bugs and issues found in 1.0.4, including the three failing tests (GPU memory check on AMD, GUI tab count and orb timer, privileged-package symlink check).
- Security pass before going public: API token and session handling, jobs API, and application file-access scope.
- Remove any private data from the repository before it is made public.
- Model Database: discover and download user-selected models from the Ollama library and Hugging Face (GGUF), filtered by what fits each machine; one-click pull with confirm, cached for offline use.
- Publish to the public repository with a full app description, install instructions, and a bug-reporting path.

## 1.0.6 - Themes
- User-definable custom themes.

## 1.0.7 - Build from a reference
- Stronger coding: rebuild an application or website from a reference, screenshot, or spec.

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
