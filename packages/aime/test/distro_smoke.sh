#!/bin/sh
# Run the first-run check in a distro container. Usage: distro_smoke.sh IMAGE MANAGER BUNDLE
set -eu
image=$1
manager=$2
bundle=$3
here=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
root=$(CDPATH= cd -- "$here/../../.." && pwd)
bundle_dir=$(CDPATH= cd -- "$(dirname "$bundle")" && pwd)
bundle_name=$(basename "$bundle")
docker run --privileged --rm \
	-v "$root":/src:ro \
	-v "$bundle_dir/$bundle_name":/bundle/AIME.flatpak:ro \
	"$image" \
	sh /src/packages/aime/test/distro_inside.sh "$manager" /bundle/AIME.flatpak
