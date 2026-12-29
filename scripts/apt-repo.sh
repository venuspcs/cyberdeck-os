#!/bin/sh
# Build the signed Cyberdeck OS apt repository.
#
#   scripts/apt-repo.sh [OUTDIR]        (default: build/apt-repo/site)
#
# Output is a static tree for GitHub Pages:
#   OUTDIR/apt/dists/trixie/{InRelease,Release,Release.gpg,main/binary-{amd64,arm64}/Packages*}
#   OUTDIR/apt/pool/main/<letter>/<package>/*.deb
#   OUTDIR/apt/cyberdeck-archive-keyring.{gpg,asc}, OUTDIR/apt/cyberdeck.sources
#
# Signing key, one of:
#   CYBERDECK_APT_SIGNING_KEY  armored private key (the GitHub Actions secret)
#   CYBERDECK_APT_GNUPGHOME    an existing GnuPG home that holds the key
# Without either, the script exits 0 and publishes nothing. It never
# generates a private key and never writes one into OUTDIR.
set -eu

REPO="$(CDPATH='' cd -- "$(dirname "$0")/.." && pwd)"
OUT="${1:-${REPO}/build/apt-repo/site}"
SUITE=trixie
COMPONENT=main
ARCHS="amd64 arm64"
# Only this key may sign the repository. It matches the public key in
# packages/cyberdeck-archive-keyring.
EXPECTED_FPR="${CYBERDECK_APT_KEY_FPR:-959EF060D24780D52F7CF61DF6F2F37A1B955730}"
FTPARCHIVE="${APT_FTPARCHIVE:-apt-ftparchive}"

work=$(mktemp -d)
cleanup() { rm -rf "${work}"; }
trap cleanup EXIT

if [ -n "${CYBERDECK_APT_SIGNING_KEY:-}" ]; then
	export GNUPGHOME="${work}/gnupg"
	mkdir -m 0700 "${GNUPGHOME}"
	printf '%s\n' "${CYBERDECK_APT_SIGNING_KEY}" | gpg --batch --quiet --import 2>/dev/null
elif [ -n "${CYBERDECK_APT_GNUPGHOME:-}" ]; then
	export GNUPGHOME="${CYBERDECK_APT_GNUPGHOME}"
else
	echo "No signing key (CYBERDECK_APT_SIGNING_KEY or CYBERDECK_APT_GNUPGHOME). Nothing to publish."
	exit 0
fi

if ! gpg --batch --with-colons --list-secret-keys "${EXPECTED_FPR}" >/dev/null 2>&1; then
	echo "The signing key ${EXPECTED_FPR} is not available. Refusing to sign." >&2
	exit 1
fi

# 1. Build every package that ships through the repository.
debs="${work}/debs"
mkdir -p "${debs}"
sh "${REPO}/packages/cyberdeck-archive-keyring/build-deb.sh" "${debs}"
sh "${REPO}/packages/cyberdeck-nas/build-deb.sh" "${debs}"
sh "${REPO}/packages/nvidia-update/build-deb.sh" "${work}/nvidia" >/dev/null
cp "${work}"/nvidia/*.deb "${debs}/"
sh "${REPO}/packages/cybershield/build-deb.sh" "${debs}"
sh "${REPO}/packages/cyberdeck-password-manager/build-deb.sh" "${debs}"
sh "${REPO}/packages/cyberdeck-app-store/build-deb.sh" "${debs}"

# 2. Lay out the pool.
rm -rf "${OUT}/apt"
apt="${OUT}/apt"
for deb in "${debs}"/*.deb; do
	pkg=$(dpkg-deb -f "${deb}" Package)
	first=$(printf '%s' "${pkg}" | cut -c1)
	dest="${apt}/pool/${COMPONENT}/${first}/${pkg}"
	mkdir -p "${dest}"
	cp "${deb}" "${dest}/"
done

# 3. Indexes.
for ARCH in ${ARCHS}; do
	bin="${apt}/dists/${SUITE}/${COMPONENT}/binary-${ARCH}"
	mkdir -p "${bin}"
	( cd "${apt}" && "${FTPARCHIVE}" packages "pool/${COMPONENT}" ) > "${work}/Packages.all"
	awk -v arch="${ARCH}" 'BEGIN{RS="";ORS="\n\n"} {a=""; n=split($0, L, "\n"); for(i=1;i<=n;i++) if (L[i] ~ /^Architecture: /) a=substr(L[i],15); if (a==arch || a=="all") print $0}' "${work}/Packages.all" > "${bin}/Packages"
	gzip -9n -k "${bin}/Packages"
	xz -9 -k "${bin}/Packages"
	cat > "${bin}/Release" <<REL
Archive: ${SUITE}
Component: ${COMPONENT}
Origin: Cyberdeck OS
Label: Cyberdeck OS
Architecture: ${ARCH}
REL
done
"${FTPARCHIVE}" \
	-o "APT::FTPArchive::Release::Origin=Cyberdeck OS" \
	-o "APT::FTPArchive::Release::Label=Cyberdeck OS" \
	-o "APT::FTPArchive::Release::Suite=${SUITE}" \
	-o "APT::FTPArchive::Release::Codename=${SUITE}" \
	-o "APT::FTPArchive::Release::Architectures=${ARCHS}" \
	-o "APT::FTPArchive::Release::Components=${COMPONENT}" \
	-o "APT::FTPArchive::Release::Description=Cyberdeck OS packages" \
	release "${apt}/dists/${SUITE}" > "${work}/Release"
mv "${work}/Release" "${apt}/dists/${SUITE}/Release"

# 4. Sign.
rel="${apt}/dists/${SUITE}/Release"
gpg --batch --yes --local-user "${EXPECTED_FPR}" --digest-algo SHA512 \
	--clearsign --output "${apt}/dists/${SUITE}/InRelease" "${rel}"
gpg --batch --yes --local-user "${EXPECTED_FPR}" --digest-algo SHA512 \
	--armor --detach-sign --output "${rel}.gpg" "${rel}"

# 5. Public key, source file, and a landing page.
kr="${REPO}/packages/cyberdeck-archive-keyring"
cp "${kr}/cyberdeck-archive-keyring.gpg" "${kr}/cyberdeck-archive-keyring.asc" "${kr}/cyberdeck.sources" "${apt}/"
cp "${REPO}/docs/apt-repo.md" "${apt}/README.md"
cat > "${apt}/index.html" <<'HTML'
<!doctype html>
<meta charset="utf-8">
<title>Cyberdeck OS apt repository</title>
<h1>Cyberdeck OS apt repository</h1>
<p>Signed Debian 13 (trixie) repository for Cyberdeck OS packages.</p>
<ul>
<li><a href="cyberdeck-archive-keyring.asc">Public signing key</a> (fingerprint 959E F060 D247 80D5 2F7C F61D F6F2 F37A 1B95 5730)</li>
<li><a href="cyberdeck.sources">deb822 source file</a></li>
<li><a href="dists/trixie/InRelease">dists/trixie/InRelease</a></li>
<li><a href="README.md">Setup and verification</a></li>
</ul>
HTML
touch "${OUT}/.nojekyll"
echo "Signed repository written to ${apt}"
