#!/bin/sh
# The installed system must not keep the live medium, and Debian must
# be listed once, in deb822 form.
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
mkdir -p "${tmp}/etc/apt/sources.list.d" "${tmp}/usr/share/cyberdeck/branding"
cp "${root}/branding/image/debian.sources" "${tmp}/usr/share/cyberdeck/branding/debian.sources"
cat > "${tmp}/etc/apt/sources.list" <<'EOF'
deb [trusted=yes] file:/run/live/medium trixie main
deb https://deb.debian.org/debian trixie main
EOF
cp "${root}/branding/image/debian.sources" "${tmp}/etc/apt/sources.list.d/debian.sources"
printf '%s\n' 'deb https://deb.debian.org/debian trixie main' > "${tmp}/etc/apt/sources.list.d/debian.list"
printf '%s\n' 'deb [trusted=yes] file:/run/live/medium trixie main' > "${tmp}/etc/apt/sources.list.d/live-medium.list"
printf '%s\n' 'Types: deb' 'URIs: https://download.docker.com/linux/debian' > "${tmp}/etc/apt/sources.list.d/docker.sources"
CYBERDECK_APT_ROOT="${tmp}" "${root}/installer/cyberdeck-apt-finalize"
if grep -q '/run/live/medium' "${tmp}/etc/apt/sources.list" "${tmp}/etc/apt/sources.list.d/"*; then
	echo "the live medium apt source is still present" >&2
	exit 1
fi
if grep -q '^deb ' "${tmp}/etc/apt/sources.list"; then
	echo "sources.list still has deb lines" >&2
	exit 1
fi
if [ -f "${tmp}/etc/apt/sources.list.d/debian.list" ]; then
	echo "debian.list still duplicates debian.sources" >&2
	exit 1
fi
if [ -f "${tmp}/etc/apt/sources.list.d/live-medium.list" ]; then
	echo "the live-medium source file was kept" >&2
	exit 1
fi
grep -q '^Types: deb$' "${tmp}/etc/apt/sources.list.d/debian.sources"
grep -q 'download.docker.com' "${tmp}/etc/apt/sources.list.d/docker.sources"
count=$(grep -c '^Types: deb$' "${tmp}/etc/apt/sources.list.d/debian.sources")
[ "${count}" = "3" ]
rm -rf "${tmp}"
echo "apt finalize test passed"
