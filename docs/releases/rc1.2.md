# Cyberdeck OS Release Candidate 1.2 (Homestead)

Private test build. Tag `v0.7.0-rc1.2`. AMD64 only (Full and Lite). Not a public release. Built and checked in CI only; **has not been tested on real hardware**.

- The Calamares installer no longer has an Extras / optional-packages page (Lite and Full). RC1.1 installed the base OS but did not install any extras chosen there.
- Extras install only from the desktop **Install Extras** app.
- New hardware check (`cyberdeck-hwcheck`): picks the kernel (7.3.x default, 6.12 fallback), drivers, microcode and firmware for the detected hardware. Log: `/var/log/cyberdeck-hwcheck.log`.
- Install Extras fixes: stale live-medium apt source, apt lock contention, missing man dirs, missing desktop-file-utils, "already installed" counted as failure.
- Lite now ships `conky-all` (the HUD scripts were already there). The HUD tools notify if Conky is still missing.
- Version is `rc1.2`.

See `CHANGELOG.md` for the exact modules and files removed.
