# Cyberdeck OS Release Candidate 1 (Homestead)

Private test build. Tag `v0.7.0-rc1`. AMD64 only (Full and Lite). Not a public release.

RC1 folds in every AMD64 change agreed since Beta 3.2. It is built and checked in CI only and **has not been tested on real hardware**. ARM64 and Raspberry Pi images are not part of RC1; they come after AMD64 reaches Version 1.0.0.

See the RC1 README shipped with the ISOs for the full change list, the tester checklist (Full on the Cyberdeck and the Rig, Lite on the Getac F110 G5) and known issues. Every hardware-dependent feature is marked untested until a tester confirms it.


## Not in RC1 (planned for later)

- **Cyberdeck Field Dashboard** (widget, tiles, and the BLE battery/solar driver model: Victron, Renogy, EPEver) is now a separate add-on project, delivered later through Discover.
- Cyberdeck Control Panel (finish from stub), red night-vision and high-contrast sunlight display modes, full-disk-encryption tiers (Calamares LUKS stays opt-in and off by default), extra themes/sounds/splash from the repo, the "I came from Windows/macOS/Linux" first-boot layout picker, and CI action pinning (#35). These are planned for a later build.
