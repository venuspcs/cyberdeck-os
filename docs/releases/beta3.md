# Cyberdeck OS Beta 3 (Scythe)

Published as the pre-release [v0.6.0-beta3](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.6.0-beta3).

GitHub stores each ISO part under 2 GB. Both ISOs are split into 1900M parts. `SHA256SUMS` covers every part and both joined ISOs. Lite is a single part.

## Join the parts

Download every `cyberdeck-os-amd64-full.hybrid.iso.part-*` file, every `cyberdeck-os-amd64-lite.hybrid.iso.part-*` file, and `SHA256SUMS`.

```sh
grep -E 'full.hybrid.iso.part-|lite.hybrid.iso.part-' SHA256SUMS | sha256sum -c --ignore-missing -
cat cyberdeck-os-amd64-full.hybrid.iso.part-* > cyberdeck-os-amd64-full.hybrid.iso
cat cyberdeck-os-amd64-lite.hybrid.iso.part-* > cyberdeck-os-amd64-lite.hybrid.iso
sha256sum -c --ignore-missing SHA256SUMS
```

Every line should say `OK`. Do not write a USB if a line says `FAILED`.

The full image includes AIME 1.0.6 when that Flatpak workflow has a successful run. The lite image is the repair image and opens the AIME download page instead of bundling the app.

MeshCore Web stays out of this image. The registry was not re-tested for this build, and the previous image already skipped it.

The signed apt repository is tooling only. It does not publish until a signing key is added outside this pull request, and GitHub Pages stays off.
