# AIME changelog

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
