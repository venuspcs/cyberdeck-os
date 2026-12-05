#!/bin/sh
# shellcheck disable=SC2154
# Session choice for cyberdeck-gpu. No root, no hardware.
set -eu
ROOT="$(CDPATH='' cd -- "$(dirname "$0")/.." && pwd)"
DECIDE="${ROOT}/firstboot/cyberdeck-gpu-decide.sh"
# shellcheck disable=SC1090
. "${DECIDE}"

fail=0
check() {
	name=$1
	got=$2
	want=$3
	if [ "${got}" != "${want}" ]; then
		echo "FAIL ${name}: got [${got}] want [${want}]" >&2
		fail=1
	else
		echo "ok ${name}"
	fi
}

# 550 stays on Plasma X11.
cyberdeck_session_plan 1 0 "550.163.01" "" ""
check old_session "${plan_session}" "plasmax11"
check old_display "${plan_display}" "x11"
check old_write "${plan_write_state}" "1"

# Just under the Wayland floor.
cyberdeck_session_plan 1 0 "564.99.01" "" ""
check below_session "${plan_session}" "plasmax11"
check below_display "${plan_display}" "x11"

# 565 and the 595 production branch use Plasma Wayland.
cyberdeck_session_plan 1 0 "565.57.01" "" ""
check floor_session "${plan_session}" "plasma"
check floor_display "${plan_display}" "wayland"
check floor_write "${plan_write_state}" "1"

cyberdeck_session_plan 1 0 "595.112.13" "" ""
check new_session "${plan_session}" "plasma"
check new_display "${plan_display}" "wayland"

# Unknown version on NVIDIA stays on X11.
cyberdeck_session_plan 1 0 "" "" ""
check unknown_session "${plan_session}" "plasmax11"
check unknown_display "${plan_display}" "x11"

# Kernel parameter wins over a new driver.
cyberdeck_session_plan 1 1 "595.112.13" "" ""
check forced_session "${plan_session}" "plasmax11"
check forced_display "${plan_display}" "x11"

# A manual greeter choice sticks. The last automatic choice was Wayland.
cyberdeck_session_plan 1 0 "595.112.13" "/usr/share/xsessions/plasmax11.desktop" "plasma"
check stick_session "${plan_session}" "plasmax11"
check stick_display "${plan_display}" "x11"
check stick_write "${plan_write_state}" "0"

# The automatic choice is still selected, so a newer policy may replace it.
cyberdeck_session_plan 1 0 "595.112.13" "/usr/share/xsessions/plasmax11.desktop" ""
check replace_session "${plan_session}" "plasma"
check replace_display "${plan_display}" "wayland"
check replace_write "${plan_write_state}" "1"

# AMD and Intel stay on Wayland and this script does not force the greeter.
cyberdeck_session_plan 0 0 "" "" ""
check other_session "${plan_session}" "plasma"
check other_display "${plan_display}" ""
check other_write "${plan_write_state}" "0"

# Safe graphics on any GPU.
cyberdeck_session_plan 0 1 "" "/usr/share/wayland-sessions/plasma.desktop" "plasma"
check safe_session "${plan_session}" "plasmax11"
check safe_display "${plan_display}" "x11"
check safe_write "${plan_write_state}" "1"

cyberdeck_version_ge "595.112.13" 565
check ge_yes "${plan_ge}" "1"
cyberdeck_version_ge "550.163.01" 565
check ge_no "${plan_ge}" "0"
cyberdeck_version_ge "565" 565
check ge_eq "${plan_ge}" "1"
cyberdeck_version_ge "" 565
check ge_empty "${plan_ge}" "0"

gpu="${ROOT}/firstboot/cyberdeck-gpu"
dry() {
	# shellcheck disable=SC2086
	CYBERDECK_GPU_DRY=1 CYBERDECK_GPU_DECIDE="${DECIDE}" \
		CYBERDECK_NVIDIA="$1" CYBERDECK_CMDLINE="$2" CYBERDECK_NVIDIA_VERSION="$3" \
		CYBERDECK_STATE_SESSION="$4" CYBERDECK_AUTO_SESSION="$5" \
		"${gpu}"
}
out=$(dry 1 "" "550.163.01" "" "")
check dry_old "$(printf '%s\n' "${out}" | awk -F= '/^session=/{print $2}')" "plasmax11"
check dry_old_disp "$(printf '%s\n' "${out}" | awk -F= '/^display=/{print $2}')" "x11"
out=$(dry 1 "quiet" "595.112.13" "" "")
check dry_new "$(printf '%s\n' "${out}" | awk -F= '/^session=/{print $2}')" "plasma"
check dry_new_disp "$(printf '%s\n' "${out}" | awk -F= '/^display=/{print $2}')" "wayland"
out=$(dry 1 "cyberdeck.session=x11" "595.112.13" "" "")
check dry_param "$(printf '%s\n' "${out}" | awk -F= '/^session=/{print $2}')" "plasmax11"
out=$(dry 1 "" "595.112.13" "/usr/share/xsessions/plasmax11.desktop" "plasma")
check dry_stick "$(printf '%s\n' "${out}" | awk -F= '/^session=/{print $2}')" "plasmax11"
check dry_stick_write "$(printf '%s\n' "${out}" | awk -F= '/^write_state=/{print $2}')" "0"
out=$(dry 0 "" "" "" "")
check dry_amd "$(printf '%s\n' "${out}" | awk -F= '/^session=/{print $2}')" "plasma"
check dry_amd_disp "$(printf '%s\n' "${out}" | awk -F= '/^display=/{print $2}')" ""

# Nouveau rule: the boot entry flag, or Secure Boot on with no loaded module.
cyberdeck_nouveau_plan 1 1 0 1
check nouveau_flag "${plan_nouveau}" "1"
cyberdeck_nouveau_plan 0 1 1 0
check nouveau_sb_unsigned "${plan_nouveau}" "1"
cyberdeck_nouveau_plan 0 1 1 1
check nouveau_sb_signed "${plan_nouveau}" "0"
cyberdeck_nouveau_plan 0 1 0 0
check nouveau_no_sb "${plan_nouveau}" "0"
cyberdeck_nouveau_plan 0 0 1 0
check nouveau_amd "${plan_nouveau}" "0"
out=$(dry 1 "boot=live cyberdeck.nouveau=1" "550.163.01" "" "")
check dry_nouveau "$(printf '%s\n' "${out}" | awk -F= '/^nouveau=/{print $2}')" "1"
check dry_nouveau_nvidia "$(printf '%s\n' "${out}" | awk -F= '/^nvidia=/{print $2}')" "0"
check dry_nouveau_session "$(printf '%s\n' "${out}" | awk -F= '/^session=/{print $2}')" "plasma"
out=$(CYBERDECK_SECUREBOOT=1 CYBERDECK_NVIDIA_LOADED=0 dry 1 "quiet" "550.163.01" "" "")
check dry_sb_unsigned "$(printf '%s\n' "${out}" | awk -F= '/^nouveau=/{print $2}')" "1"
out=$(CYBERDECK_SECUREBOOT=1 CYBERDECK_NVIDIA_LOADED=1 dry 1 "quiet" "550.163.01" "" "")
check dry_sb_signed "$(printf '%s\n' "${out}" | awk -F= '/^nouveau=/{print $2}')" "0"
out=$(CYBERDECK_SECUREBOOT=0 dry 1 "quiet" "550.163.01" "" "")
check dry_no_sb "$(printf '%s\n' "${out}" | awk -F= '/^nouveau=/{print $2}')" "0"
check dry_no_sb_session "$(printf '%s\n' "${out}" | awk -F= '/^session=/{print $2}')" "plasmax11"
# In nouveau mode the script must not write the forcing Xorg file or the blacklist.
gpu_src=$(cat "${gpu}")
# shellcheck disable=SC2016
case "${gpu_src}" in
	*'if [ "${nouveau}" = 1 ]; then'*) echo "ok nouveau_branch" ;;
	*) echo "FAIL nouveau_branch" >&2; fail=1 ;;
esac

if [ "${fail}" -ne 0 ]; then
	exit 1
fi
echo "nvidia session checks passed."
