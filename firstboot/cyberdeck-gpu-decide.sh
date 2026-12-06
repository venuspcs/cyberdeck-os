#!/bin/sh
# shellcheck disable=SC2034
# Pure session decision for cyberdeck-gpu. No hardware, no files.
# Source this file. It does not change the machine.
#
# cyberdeck_session_plan NVIDIA FORCE_X11 VERSION STATE_SESSION AUTO_SESSION
#   NVIDIA        1 when an NVIDIA display device is present
#   FORCE_X11     1 for nomodeset or cyberdeck.session=x11
#   VERSION       NVIDIA driver version, such as 550.163.01, or empty
#   STATE_SESSION current SDDM Session= value, or empty
#   AUTO_SESSION  session name this tool last wrote, or empty
#
# Sets plan_session, plan_display, plan_write_state, plan_ge.
# Wayland is selected for an NVIDIA driver whose major version is 565
# or newer. Older and unknown drivers stay on Plasma (X11).
# A greeter choice that differs from the last automatic choice is kept.

cyberdeck_session_basename() {
	base=${1:-}
	base=${base##*/}
	base=${base%.desktop}
	printf '%s\n' "${base}"
}

cyberdeck_version_ge() {
	version=${1:-}
	major_need=${2:-0}
	plan_ge=0
	major=${version%%.*}
	case "${major}" in
		''|*[!0-9]*) plan_ge=0; return 0 ;;
	esac
	if [ "${major}" -ge "${major_need}" ]; then
		plan_ge=1
	fi
	return 0
}

cyberdeck_session_plan() {
	nvidia=${1:-0}
	force_x11=${2:-0}
	version=${3:-}
	state_session=${4:-}
	auto_session=${5:-}
	plan_session=plasma
	plan_display=
	plan_write_state=0
	cyberdeck_version_ge "${version}" 565
	new_enough=${plan_ge}

	if [ "${force_x11}" = 1 ]; then
		plan_session=plasmax11
		plan_display=x11
	elif [ "${nvidia}" = 1 ] && [ "${new_enough}" != 1 ]; then
		plan_session=plasmax11
		plan_display=x11
	elif [ "${nvidia}" = 1 ]; then
		plan_session=plasma
		plan_display=wayland
	else
		plan_session=plasma
		plan_display=
	fi

	current=$(cyberdeck_session_basename "${state_session}")
	# Only an NVIDIA automatic choice is recorded. A manual pick is one
	# that differs from that record. The first boot has no record, so
	# the policy above is applied.
	if [ "${nvidia}" = 1 ] && [ "${force_x11}" != 1 ] && \
		[ -n "${auto_session}" ] && [ -n "${current}" ] && \
		[ "${current}" != "${auto_session}" ]; then
		plan_session=${current}
		plan_write_state=0
		case "${current}" in
			plasmax11|plasma-x11|cyberdeck|cyberdeck-safe)
				plan_display=x11
				;;
			*)
				plan_display=wayland
				;;
		esac
		return 0
	fi

	if [ "${nvidia}" = 1 ] || [ "${force_x11}" = 1 ]; then
		plan_write_state=1
	fi
	return 0
}

# cyberdeck_nouveau_plan FLAG NVIDIA SECUREBOOT LOADED
#   FLAG        1 when the kernel command line has cyberdeck.nouveau=1
#   NVIDIA      1 when an NVIDIA display device is present
#   SECUREBOOT  1 when the firmware reports Secure Boot enabled
#   LOADED      1 when the proprietary NVIDIA module is loaded
# Sets plan_nouveau. Use nouveau when the boot entry asks for it, or when
# Secure Boot is on and the proprietary module did not load (unsigned or
# not enrolled). Never leave an NVIDIA machine with no driver.
cyberdeck_nouveau_plan() {
	flag=${1:-0}
	nvidia=${2:-0}
	secureboot=${3:-0}
	loaded=${4:-1}
	plan_nouveau=0
	if [ "${flag}" = 1 ]; then
		plan_nouveau=1
	elif [ "${nvidia}" = 1 ] && [ "${secureboot}" = 1 ] && [ "${loaded}" != 1 ]; then
		plan_nouveau=1
	fi
	return 0
}
