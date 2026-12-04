# cyberdeck-archive-keyring

Public key and apt source for the Cyberdeck OS package repository.

- Repository: https://venuspcs.github.io/cyberdeck-os/apt
- Suite `trixie`, component `main`, architecture `amd64` (plus `all`)
- Key: `Cyberdeck OS Archive Signing Key <cyberdeck-os@users.noreply.github.com>`, ed25519, expires 2031-12-03
- Fingerprint: `959E F060 D247 80D5 2F7C  F61D F6F2 F37A 1B95 5730`

The package installs:

- `/usr/share/keyrings/cyberdeck-archive-keyring.gpg`
- `/etc/apt/sources.list.d/cyberdeck.sources` (a conffile)
- `/etc/apt/preferences.d/cyberdeck-archive.pref` (a conffile, pin priority 700)

Version 2026.12.05 adds the pin. Do not write `cyberdeck.sources` with a script. The package owns that file, and a second copy makes apt ask which one to keep.

Only the public key is in this repository. The private key is never committed.
