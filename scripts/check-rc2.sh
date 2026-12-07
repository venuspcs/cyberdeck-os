#!/bin/bash
# Release Candidate 2 source checks: the frozen RC2 list is wired into both editions.
set -eu
ROOT=$(CDPATH='' cd -- "$(dirname "$0")/.." && pwd)
cd "${ROOT}"
fail() { echo "check-rc2: $*" >&2; exit 1; }
has() { grep -qF -- "$2" "$1" || fail "$1 is missing: $2"; }

has version/cyberdeck-os.version 'CYBERDECK_VERSION_ID=rc2'
has branding/image/os-release 'VERSION_ID=rc2'
has scripts/build-amd64.sh 'Cyberdeck OS Release Candidate 2'
has .github/workflows/release.yml 'v0.7.0-rc2)'
has .github/workflows/release.yml 'docs/releases/rc2.md'
[ -f docs/releases/rc2.md ] || fail "docs/releases/rc2.md missing"
grep -q 'UNTESTED' docs/releases/rc2.md || fail "rc2.md must say real hardware is UNTESTED"

for list in packages/amd64/lite.list.chroot packages/amd64/full.list.chroot; do
	for p in openjdk-25-jdk okular cheese libreoffice-writer libreoffice-calc libreoffice-impress libreoffice-plasma python3-pyqt6; do
		grep -qx "${p}" "${list}" || fail "${list} lacks ${p}"
	done
done
grep -qx ffmpeg packages/amd64/lite.list.chroot || fail "lite lacks ffmpeg"
grep -qx libreoffice-kf6 packages/amd64/lite.list.chroot || fail "lite lacks libreoffice-kf6"
grep -q 'openjdk-25-jdk' firstboot/cyberdeck-ai-tools || fail "Ghidra still uses an old JDK"
grep -q 'openjdk-21-jdk' firstboot/cyberdeck-ai-tools && fail "Ghidra still installs openjdk-21-jdk"

# VS Code: the package on both editions, no duplicate launcher.
[ ! -e branding/image/applications/code.desktop ] || fail "duplicate code.desktop is back"
has installer/cyberdeck-apply-image 'rm -f /usr/local/share/applications/code.desktop'
sed -n '/^if \[ "${1:-}" = "--packages" \]; then$/,/^fi$/p' installer/cyberdeck-apply-image | grep -q 'apt-get install -y code' \
	|| fail "apply-image --packages does not install code"

# Every RC2 file lands in the image.
for f in extras-recipes.sh cyberdeck-open-web cyberdeck-seeker cyberdeck-esphome-dashboard cyberdeck-convert-mp4 \
	cyberdeck-steam-notice cyberdeck-home-perms cyberdeck-nvidia-container-toolkit cyberdeck-nomad-autoinstall \
	cyberdeck-ollama-bridge.socket cyberdeck-ollama-bridge.service cyberdeck_ui.py cyberdeck-windows-picker \
	cyberdeck-convert-to-mp4.desktop kf5-education.directory cyberdeck-navigate.menu \
	control-panel/cyberdeck-control-panel nvidia-container-toolkit-keyring.gpg; do
	grep -qF -- "${f}" build/amd64/auto/config || fail "auto/config does not install ${f}"
done
has branding/image/servicemenus/cyberdeck-convert-to-mp4.desktop 'Exec=/usr/bin/cyberdeck-convert-mp4 %F'
has branding/image/menu/kf5-education.directory 'Name=Navigate'
has firstboot/cyberdeck-nomad-autoinstall 'vaultwarden'
has firstboot/cyberdeck-nomad-setup 'cyberdeck-nomad-autoinstall'
has firstboot/cyberdeck-nomad-setup 'cyberdeck-nvidia-container-toolkit'

# Install Extras rows.
for id in android-studio github copilot esphome esptool-js esp-flasher waydroid gnucash kmymoney homebank \
	money-manager-ex firefly-iii qalculate kcalc octave gnuplot r-base pspp gpxsee qgroundcontrol gpsbabel seeker \
	k3b k3b-utilities qflipper sdrpp gqrx sdrconnect gnuradio sigdigger qspectrumanalyzer; do
	awk -F'\t' -v id="${id}" '$2 == id { f = 1 } END { exit !f }' branding/image/extras-catalog.txt \
		|| fail "extras catalog lacks ${id}"
done
awk -F'\t' '{ print $2, $3 }' branding/image/extras-catalog.txt | grep -qi 'mission.planner' && fail "Mission Planner must not be in the catalog"

# Upgrade script travels with a matching checksum.
(cd docs/releases/rc2-upgrade && sha256sum -c --quiet rc2-inplace.sh.sha256) || fail "rc2-inplace.sh sha256 mismatch"
bash -n docs/releases/rc2-upgrade/rc2-inplace.sh

# Self-tests of the new tools.
sh -n firstboot/cyberdeck-home-perms
bash -n firstboot/cyberdeck-esphome-dashboard
firstboot/cyberdeck-convert-mp4 --self-test
firstboot/cyberdeck-steam-notice --self-test
firstboot/cyberdeck-nvidia-container-toolkit --self-test
firstboot/cyberdeck-nomad-autoinstall --self-test
if python3 -c 'import PyQt6.QtWidgets' 2>/dev/null; then
	QT_QPA_PLATFORM=offscreen control-panel/cyberdeck-control-panel --self-test
	QT_QPA_PLATFORM=offscreen control-panel/cyberdeck-windows-picker --self-test
else
	python3 -m py_compile control-panel/cyberdeck_ui.py
	python3 - <<'PY'
import ast, pathlib
for f in ("control-panel/cyberdeck-control-panel", "control-panel/cyberdeck-windows-picker"):
    ast.parse(pathlib.Path(f).read_text(), f)
PY
	echo "PyQt6 not installed here: control panel and picker syntax-checked only"
fi
echo "rc2 checks passed"
