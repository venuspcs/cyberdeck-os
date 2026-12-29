# Cyberdeck OS apt repository

Cyberdeck OS's own packages ship from a signed apt repository on GitHub Pages, so an installed machine can take updates with `apt upgrade` instead of a new ISO.

**Status: published for Beta 3.1 testing.** The repository has been checked with signatures, `apt-get update`, and a test install in a clean Debian 13 container. It has not been tested on hardware.

| | |
| --- | --- |
| URL | `https://venuspcs.github.io/cyberdeck-os/apt` |
| Suite / component / arch | `trixie` / `main` / `amd64` (and `all`) |
| Key | Cyberdeck OS Archive Signing Key, ed25519, expires 2031-12-03 |
| Fingerprint | `959E F060 D247 80D5 2F7C  F61D F6F2 F37A 1B95 5730` |
| Public key | [`apt/cyberdeck-archive-keyring.asc`](https://venuspcs.github.io/cyberdeck-os/apt/cyberdeck-archive-keyring.asc), [`.gpg`](https://venuspcs.github.io/cyberdeck-os/apt/cyberdeck-archive-keyring.gpg) |

## Packages

| Package | What it is |
| --- | --- |
| `cyberdeck-archive-keyring` | The public key and `/etc/apt/sources.list.d/cyberdeck.sources` |
| `cyberdeck-nas` | Local disk dashboard |
| `cyberdeck-nvidia-update` | In-place NVIDIA 595 driver updater (untested on hardware) |
| `cyberdeck-password-manager` | Cyberdeck Password Manager 1.0.0, the free offline password manager for Linux (`amd64` and `arm64`) |

## Add the repository

```sh
sudo curl -fsSLo /usr/share/keyrings/cyberdeck-archive-keyring.gpg \
  https://venuspcs.github.io/cyberdeck-os/apt/cyberdeck-archive-keyring.gpg
gpg --show-keys /usr/share/keyrings/cyberdeck-archive-keyring.gpg   # check the fingerprint above
sudo curl -fsSLo /etc/apt/sources.list.d/cyberdeck.sources \
  https://venuspcs.github.io/cyberdeck-os/apt/cyberdeck.sources
sudo apt update
sudo apt install cyberdeck-archive-keyring
```

After that, `cyberdeck-archive-keyring` owns the key and the source file, so key changes arrive through `apt upgrade`. Do not keep a hand-written `cyberdeck.sources` beside the package. Apt will stop and ask which copy to keep.

Version **2026.12.05** of that package also installs `/etc/apt/preferences.d/cyberdeck-archive.pref`, which pins origin `Cyberdeck OS` at priority 700 so a Cyberdeck package wins over Debian when both have the same name. The Beta 3.1 image installs this package. It does not write the source file itself.

This branch builds 2026.12.05. Publishing it to the live repository needs the apt signing key, which is not in this tree. Until that publish, an existing machine that already has 2026.12.04 can add the pin by hand:

```
Package: *
Pin: release o=Cyberdeck OS
Pin-Priority: 700
```

Save that as `/etc/apt/preferences.d/cyberdeck-archive.pref`.

The source file:

```
Types: deb
URIs: https://venuspcs.github.io/cyberdeck-os/apt
Suites: trixie
Components: main
Architectures: amd64
Signed-By: /usr/share/keyrings/cyberdeck-archive-keyring.gpg
```

## Verify without apt

```sh
scripts/apt-repo-verify.sh https://venuspcs.github.io/cyberdeck-os/apt
```

It checks `InRelease` and `Release.gpg` against the public key in `packages/cyberdeck-archive-keyring/`, then the `Packages` hash and every `.deb` hash.

## Publish

Two paths build the same tree with `scripts/apt-repo.sh`:

- **GitHub Actions** (`.github/workflows/apt-repo.yml`). Runs on pushes to `main` that touch the packaged files, or by hand. It signs with the `CYBERDECK_APT_SIGNING_KEY` repository secret and pushes the result to `apt/` on the `gh-pages` branch. Without the secret it only builds the packages.
- **By hand** from a machine that holds the key:

  ```sh
  CYBERDECK_APT_GNUPGHOME=/path/to/gnupg-home APT_FTPARCHIVE=apt-ftparchive scripts/apt-repo.sh
  scripts/apt-repo-verify.sh build/apt-repo/site/apt
  ```

  Then copy `build/apt-repo/site/apt` to `apt/` on the `gh-pages` branch and push.

GitHub Pages serves the `gh-pages` branch, root folder. The repository lives under `apt/` so the rest of the Pages site stays free for other pages.

To ship a new version of a package, raise its version in its `build-deb.sh` or `debian/control`. Apt only upgrades to a higher version.

## Signing key

The private key is never in this repository, in a release, or in a log. Only the maintainer and the `CYBERDECK_APT_SIGNING_KEY` secret hold it. `scripts/apt-repo.sh` refuses to sign with any key other than the fingerprint above, and it never generates a key.

If the key is lost, the repository can't be updated and a new key has to be shipped in a new `cyberdeck-archive-keyring`, signed by the old key while it still exists. If it leaks, publish the revocation certificate and ship a new key.

This document is licensed under [CC BY 4.0](../LICENSE-docs).
