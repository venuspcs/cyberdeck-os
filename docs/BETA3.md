# Cyberdeck OS Beta 3 (Scythe)

Beta 3 is a test image. The planned tag is `v0.6.0-beta3`. That tag is not created by the image branch. Publishing it runs the release workflow.

The full image bundles AIME 1.0.6. The lite image keeps a shortcut that opens the AIME download page.

NVIDIA systems use the open 595 driver. Plasma Wayland is the default session when the driver is 565 or newer. Plasma (X11) stays available in SDDM and in the Safe graphics menu entry. A 7.3 kernel is used only when the open module builds against the trixie-backports headers. The Debian 13 6.12 kernel remains installed as the fallback.

Join instructions for the split ISO are in `docs/releases/beta3.md`.
