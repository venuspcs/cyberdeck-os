# Cyberdeck OS Release Candidate 1.2 (Homestead)
RC1.2 is out as a public pre-release for AMD64, in Full and Lite. It fixes everything the RC1.1 upgrade tripped over.

The fixes were applied by hand on two real machines today and they worked. A Full desktop on kernel 7.3 with NVIDIA 595 is running Chrome, the extras and Artex. A Lite AMD laptop on kernel 7.3 has Chrome, Grok Bot and Conky installed.

The packaged ISOs and the combined RC1.1 to RC1.2 upgrade script were smoke-tested in a VM.

Lite is a smaller download, not a stripped-down edition. Its Install Extras offers everything Full has, with "Everything in Full" set apart at the top of the list.

What's fixed: the Secure Boot key prompt can no longer hang an install. Artex setup is fixed on Lite and Full. Chrome and Grok Bot ship on Lite. Flatpak extras install once, system-wide. AIME installs the newest release.

Already on RC1.1? Grab rc1.2-inplace.sh, its .sha256 and rc1.2-upgrade-README.md from this release, check the sum, then run sudo bash rc1.2-inplace.sh.

Fresh install? Download every .part- file for your edition plus SHA256SUMS. Join them with cat cyberdeck-os-amd64-full.hybrid.iso.part-* > cyberdeck-os-amd64-full.hybrid.iso (use lite for Lite), then run sha256sum -c --ignore-missing SHA256SUMS. Every line should say OK.

Learn more: https://github.com/venuspcs/cyberdeck-os/blob/v0.7.0-rc1.2/CHANGELOG.md
