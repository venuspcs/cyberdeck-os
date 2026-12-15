#!/bin/sh
# Shared download helper for the ISO build. A short network drop (for example
# "curl: (56) Recv failure: Connection reset by peer") must not stop the build.
#
#   cyberdeck_fetch URL FILE [curl options...]   download to FILE, retrying
#   cyberdeck_retry_cmd COMMAND [args...]        run any download command, retrying
#
# curl retries inside itself (--retry ... --retry-all-errors). --remove-on-error
# deletes a half-downloaded FILE, so a failed try never leaves a partial file.
# The outer loop also covers a failure curl does not retry. Callers still check
# the checksum of FILE afterwards; this helper never skips that.

CYBERDECK_CURL_RETRY="--retry 5 --retry-delay 5 --retry-all-errors --connect-timeout 30 --remove-on-error"
CYBERDECK_NET_TRIES="${CYBERDECK_NET_TRIES:-3}"
CYBERDECK_NET_WAIT="${CYBERDECK_NET_WAIT:-10}"

cyberdeck_retry_cmd() {
	_try=1
	while :; do
		if "$@"; then
			return 0
		fi
		if [ "${_try}" -ge "${CYBERDECK_NET_TRIES}" ]; then
			echo "Network problem: '$1' failed ${_try} times. Giving up." >&2
			return 1
		fi
		echo "Network problem: '$1' failed (try ${_try} of ${CYBERDECK_NET_TRIES}). Waiting ${CYBERDECK_NET_WAIT}s and trying again..." >&2
		_try=$((_try + 1))
		sleep "${CYBERDECK_NET_WAIT}"
	done
}

cyberdeck_fetch() {
	_url="$1"
	_file="$2"
	shift 2
	# shellcheck disable=SC2086
	cyberdeck_retry_cmd curl -fsSL ${CYBERDECK_CURL_RETRY} "$@" -o "${_file}" "${_url}"
}
