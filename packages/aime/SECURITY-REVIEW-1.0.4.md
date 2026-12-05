# AIME 1.0.4 security review

Reviewed for this branch: the loopback API token and `aime_session` cookie, the jobs API, peer pairing, command execution, and the Flatpak filesystem permissions. This is a source review of `packages/aime`. It is not a penetration test.

## Fixed in this branch

- A short or old pairing code no longer fails quietly. The peer port stays closed, and the Peers tab says to generate a new code. The setup API still refuses a pairing secret typed by the client.
- Chat no longer tells a model that it may invent tool or test results. Requests to scan, audit, evaluate, or use tools start a job.
- Failed jobs write `~/AIME-Projects/<project>/.aime/job-<id>.log` (mode 0600) and the Jobs tab can show, copy, and save that text. The log is the job id, status, events, and result. It does not include the API token or the pairing secret.
- Model discovery download starts only when the request sets `confirm: true`, and the model name is limited to letters, numbers, and `._/: -`.
- A host copy of AIME already listening on port 8765 is reported. This Flatpak does not stop that process and does not delete `~/.local/opt/aime`.

## What was checked

**API token.** `loadSessionToken` keeps a 64-hex token in the user runtime directory, mode 0600. `bearerMatches` compares with `timingSafeEqual`. Agents do not receive this token. A job token is a separate random value and only authorizes filing a root request for that job.

**Cookie.** `GET /` sets `aime_session` as HttpOnly and SameSite=Strict. It is accepted only when `Sec-Fetch-Site` is `same-origin`. The service is HTTP on 127.0.0.1, so the Secure flag would stop the cookie from being stored. That is an accepted limit of loopback HTTP, not an open hole: a page on another origin is rejected.

**Jobs API.** Local routes require the bearer token or the same-origin cookie. Project names are resolved under the projects root and `..` is rejected. `git clone` accepts only an `https://` URL and rejects a leading dash. Peer job routes stay off unless `peer.remoteJobs` is set, which it is not by default.

**Commands.** The agent runs in bubblewrap, or in the Flatpak portal sandbox. `flatpak-spawn --host` is refused for the agent. `commandpolicy` blocks piping a download into a shell, talking to the local API, and host bus tools. The agent can still run a shell inside the project. That is what a coding job is. A hostile file in the project can try to steer the model. The sandbox is the boundary. This review does not treat that as a newly open issue.

**Pairing.** The peer port opens only for a 64-hex secret, with pairing switched on, and with an allowlist entry. The secret is not placed on peer HTTP headers. The setup view returns whether a key exists and a fingerprint. It does not return the secret.

**Root.** The daemon does not run root commands. A request is queued. The window runs one command the user approved, through an interactive prompt. There is no standing sudo.

**Flatpak files.** The manifest grants `~/AIME-Projects`, `/media`, `/mnt`, and `/run/media`, plus read-only editor config. `/media` and `/mnt` are wide so a chosen second drive can be read. This branch does not add filesystem permission. Network is shared because Flatpak cannot limit it to the peer port; the process still binds the window to 127.0.0.1 and opens 8766 only when pairing is on.

## Still true, and accepted

- Anyone who can read this user's runtime directory can read the API token. Another user on the machine cannot. That is the same boundary as the rest of the user session.
- The jobs list returns task text to a caller who already has the token.
- The agent shell inside a project is intentional. The policy file is a short denylist, not a full shell parser.

## Not shipped as an open issue

No unauthenticated jobs route, path escape, or pairing-key leak was left open in the paths reviewed above. Items in "Still true" are the product's trust boundary, not defects to patch in this branch.
