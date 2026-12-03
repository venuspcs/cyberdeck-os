#!/bin/sh
# Build a signed apt repository with reprepro.
# The private key is the CYBERDECK_APT_SIGNING_KEY secret. This script
# refuses to generate or write a private key of its own.
set -eu
if [ -z "${CYBERDECK_APT_SIGNING_KEY:-}" ]; then
	echo "CYBERDECK_APT_SIGNING_KEY is not set. Nothing to publish."
	exit 0
fi
work=$(mktemp -d)
printf '%s\n' "${CYBERDECK_APT_SIGNING_KEY}" | gpg --batch --import
key=$(gpg --with-colons --list-secret-keys | awk -F: '/^fpr:/ { print $10; exit }')
if [ -z "${key}" ]; then
	echo "The signing secret did not import." >&2
	exit 1
fi
mkdir -p "${work}/conf"
cat > "${work}/conf/distributions" <<EOF
Origin: Cyberdeck OS
Label: Cyberdeck OS
Codename: trixie
Architectures: amd64
Components: main
SignWith: ${key}
EOF
echo "reprepro tree is ready in ${work}. Publishing to Pages is a separate step."
