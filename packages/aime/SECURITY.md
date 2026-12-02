# AIME security

AIME is a local coding agent. It runs as the desktop user. It does not get root or sudo on its own host, and it does not add a sudoers rule.

This note is the model for version 1.0.5. It is a description of the controls in the source, not a third-party audit.

## Report a vulnerability

Open a private advisory: <https://github.com/venuspcs/cyberdeck-os/security/advisories/new>

Say that the report is about AIME, which version you are running, and what you can reach. Do not put vulnerability details in a public issue. A public bug report is for crashes and wrong behavior: <https://github.com/venuspcs/cyberdeck-os/issues/new?template=aime_bug.yml>

## What AIME is allowed to do

- The window, the API, and the agent run as you.
- The API listens on `127.0.0.1` and on a Unix socket in your runtime directory (`api.sock`, mode 0600). It does not listen on a LAN address.
- A second port, TCP 8766, stays closed until pairing is on, the pairing secret is a 64-character hex value AIME generated, and you have allowlisted the other machine. That port is TLS. The pairing secret is not sent as an HTTP header.
- Root work is a request. The window shows the command. You approve it in the desktop password prompt, once. The agent cannot run that command itself.

## API token and the session cookie

The token is 64 hex characters in `$XDG_RUNTIME_DIR/aime/api-token`, mode 0600. It is created at startup and replaced when the file is older than 12 hours. The desktop app reads that file and sends `Authorization: Bearer`. The token is not written to the log, the job log, or a peer request.

`GET /` sets an `aime_session` cookie (HttpOnly, SameSite=Strict, 12-hour Max-Age) only when the TCP client is this same user, or when the client is on the 0600 Unix socket. The cookie is the same value as the token. It is accepted only with `Sec-Fetch-Site: same-origin`, so a browser page from another site cannot use it. The service is HTTP on loopback, so the Secure flag is not set: a Secure cookie would not be stored.

On Linux, another user on the same machine can open `127.0.0.1`. AIME reads `/proc/net/tcp` for that connection and refuses it when the client uid is not the user running AIME. The session cookie is not issued to that connection. `GET /api/peer/info` on the local port requires the bearer token or the same-origin cookie. The peer port still serves `/api/peer/info` after the TLS handshake.

The model bridge `POST /llm/...` stays without the bearer token. The agent sandbox has no copy of the token. It reaches the bridge through a socket in the project directory, and that connection is still from this user. Another user's connection is refused by the uid check.

The Unix socket does not carry a TCP uid. It is mode 0600, so only this user can connect, and those requests are accepted without repeating the bearer token. Anyone who can read this user's runtime directory can already read the token file. That is the same boundary as the rest of the login session.

## Jobs

A job name is resolved under the projects root. `..` is rejected. If the project directory is a symlink, or its parent resolves outside that root, the job is refused.

The agent runs in bubblewrap when AIME is not in a Flatpak: the filesystem is read-only, the project directory is the writable bind, `/tmp` is a private tmpfs, and the session bus, AIME config, AIME data, and `~/.ssh` are hidden. The network namespace is unshared. `sudo`, `pkexec`, `su`, `doas`, and `sudoedit` in the agent are shims that only file a request and exit 126.

Inside Flatpak, the agent uses `flatpak-spawn --sandbox` with `--no-network`. It does not get `--host`. The exposed paths are the project, the model socket, and a private home under AIME's data directory, not your real home. `HOME` from the caller cannot replace that private home.

A read-only job (the scratch project, unless you set `readOnly` to false, and every system-inspection task) also blocks `chmod`, `chown`, and the other metadata commands. The command policy blocks a download piped into a shell, calls to the local API, and host bus tools.

A job cannot grant itself root. There is no sudoers file. The daemon runs `sudo -k` before an agent starts so a cached credential is dropped. The password you may optionally remember in the window is process memory only, and it is used only for the allowlisted install helper, never for an agent request.

## Flatpak files

The Flatpak does not mount your whole home or your whole disk. It can create `~/AIME-Projects`. It can read the editor config folders it needs to see a hand-installed Cline (`xdg-config/Code`, `xdg-config/VSCodium`, `xdg-config/Code - OSS`, and the matching extension directories), and KDE's `kdeglobals` for the scale factor. `/media`, `/mnt`, and `/run/media` are mounted so a folder you pick on a second drive can be used. Those three prefixes are the wide part of the grant. The app's own config and data stay in the per-app directories and are not redirected over a host folder.

Network is shared because Flatpak cannot limit it to the peer port. The process still binds the window to `127.0.0.1` and opens 8766 only when pairing is on.

## Still true

- A process you run yourself can read the token file and call the API. AIME does not try to hide from the user who started it.
- The agent can read files that the sandbox does not hide. Writes stay in the project.
- The shell inside a project is what a coding job is. A file in that project can try to steer the model. The sandbox is the boundary.
- If `/proc/net/tcp` cannot be read, AIME cannot see the other user's uid. It then does not issue the session cookie. The bearer token is still required for the local API. The `/llm` bridge stays open to loopback in that case, because the agent has no token.
