#!/bin/sh
# Build aime-priv_<version>_all.deb. The package installs only the helper
# and its polkit policy. It does not add a sudoers rule.
set -eu

here=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
ver=${1:-1.0.0}
dest=${2:-$here/aime-priv_${ver}_all.deb}
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT

mkdir -p "$stage/DEBIAN" "$stage/usr/libexec/aime" "$stage/usr/share/polkit-1/actions"
install -m 0755 "$here/aime-priv" "$stage/usr/libexec/aime/aime-priv"
install -m 0644 "$here/io.github.venuspcs.AIME.policy" "$stage/usr/share/polkit-1/actions/io.github.venuspcs.AIME.policy"
cat > "$stage/DEBIAN/control" <<EOF
Package: aime-priv
Version: ${ver}
Section: admin
Priority: optional
Architecture: all
Maintainer: AIME <https://github.com/venuspcs/cyberdeck-os>
Depends: polkitd
Description: Allowlisted install helper for AIME
 Places /usr/libexec/aime/aime-priv and its polkit policy on the system.
 The policy requires an administrator password every time.
 AIME may reuse a password only while its own Remember-password timer
 is active, and only for the helper's install, update, and repair actions.
 No sudoers rule is installed.
EOF

dpkg-deb --root-owner-group --build "$stage" "$dest" >/dev/null
echo "$dest"
