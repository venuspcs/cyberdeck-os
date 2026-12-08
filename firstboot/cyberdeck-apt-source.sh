#!/bin/sh
# One deb822 file per third-party repository.
# Two files for the same URI with different Signed-By values make apt
# report "Conflicting values set for option Signed-By" and refuse every
# package. Replace the keeper and delete the other matches.
cyberdeck_ensure_apt_source() {
	name="$1"
	token="$2"
	body="$3"
	dir=/etc/apt/sources.list.d
	mkdir -p "${dir}"
	keeper="${dir}/${name}.sources"
	printf '%s\n' "${body}" > "${keeper}"
	for f in "${dir}"/*; do
		[ -f "${f}" ] || continue
		[ "${f}" = "${keeper}" ] && continue
		if grep -Fq "${token}" "${f}"; then
			rm -f "${f}"
			echo "removed duplicate apt source ${f}"
		fi
	done
}

cyberdeck_clear_duplicate_sources_list() {
	printf '%s\n' '# Cyberdeck OS apt sources live in /etc/apt/sources.list.d/debian.sources' \
		> /etc/apt/sources.list
	rm -f /etc/apt/sources.list.d/debian.list \
		/etc/apt/sources.list.d/backports.list \
		/etc/apt/sources.list.d/cyberdeck-backports.list
}

# shellcheck source=/dev/null
if [ -r /usr/lib/cyberdeck/net-retry.sh ]; then
	. /usr/lib/cyberdeck/net-retry.sh
fi
if ! command -v cyberdeck_fetch >/dev/null 2>&1; then
	# Older images without the helper: one plain try, as before.
	cyberdeck_fetch() { curl -fsSL -o "$2" "$1"; }
fi

cyberdeck_fetch_key() {
	url="$1"
	dest="$2"
	if [ -s "${dest}" ]; then
		return 0
	fi
	mkdir -p "$(dirname "${dest}")"
	tmp=$(mktemp)
	# Download to a file first (with retries) so a dropped connection can never
	# leave a half key. The dearmor step runs only on a complete download.
	if ! cyberdeck_fetch "${url}" "${tmp}"; then
		rm -f "${tmp}"
		return 1
	fi
	case "${url}" in
		*.gpg)
			# Already a binary keyring. Dearmor would corrupt it.
			;;
		*)
			if ! gpg --dearmor < "${tmp}" > "${tmp}.gpg"; then
				rm -f "${tmp}" "${tmp}.gpg"
				return 1
			fi
			mv "${tmp}.gpg" "${tmp}"
			;;
	esac
	install -m 0644 "${tmp}" "${dest}"
	rm -f "${tmp}"
}

# Brave is already in the image as brave-browser.sources. Extras must
# not add brave.sources with a second Signed-By.
cyberdeck_brave_apt_source() {
	key=/usr/share/keyrings/brave-browser-archive-keyring.gpg
	cyberdeck_fetch_key \
		https://brave-browser-apt-release.s3.brave.com/brave-browser-archive-keyring.gpg \
		"${key}" || return 1
	cyberdeck_ensure_apt_source brave-browser \
		brave-browser-apt-release.s3.brave.com \
		"Types: deb
URIs: https://brave-browser-apt-release.s3.brave.com/
Suites: stable
Components: main
Architectures: amd64
Signed-By: ${key}"
}

cyberdeck_chrome_apt_source() {
	cyberdeck_ensure_apt_source google-chrome \
		dl.google.com/linux/chrome/deb \
		"Types: deb
URIs: https://dl.google.com/linux/chrome/deb/
Suites: stable
Components: main
Architectures: amd64
Signed-By: /etc/apt/keyrings/google-chrome.gpg"
}

# Grok Bot is part of the base image on Lite and Full (Lite installs it while the image is
# built; Full through first-boot extras), so this source is also used outside extras.
cyberdeck_grok_bot_apt_source() {
	cyberdeck_fetch_key https://downloads.cursor.com/keys/anysphere.asc /etc/apt/keyrings/grok-bot.gpg || return 1
	cyberdeck_ensure_apt_source grok-bot \
		downloads.cursor.com/aptrepo \
		"Types: deb
URIs: https://downloads.cursor.com/aptrepo
Suites: grok-bot
Components: main
Architectures: amd64
Signed-By: /etc/apt/keyrings/grok-bot.gpg"
}

cyberdeck_extra_apt_sources() {
	cyberdeck_clear_duplicate_sources_list
	cyberdeck_grok_bot_apt_source || true
	cyberdeck_brave_apt_source || true
	cyberdeck_fetch_key https://updates.signal.org/desktop/apt/keys.asc /etc/apt/keyrings/signal-desktop.gpg || true
	cyberdeck_ensure_apt_source signal \
		updates.signal.org/desktop/apt \
		"Types: deb
URIs: https://updates.signal.org/desktop/apt
Suites: xenial
Components: main
Architectures: amd64
Signed-By: /etc/apt/keyrings/signal-desktop.gpg"
	cyberdeck_fetch_key https://packages.microsoft.com/keys/microsoft.asc /etc/apt/keyrings/microsoft.gpg || true
	cyberdeck_ensure_apt_source vscode \
		packages.microsoft.com/repos/code \
		"Types: deb
URIs: https://packages.microsoft.com/repos/code
Suites: stable
Components: main
Architectures: amd64
Signed-By: /etc/apt/keyrings/microsoft.gpg"
	cyberdeck_fetch_key https://www.virtualbox.org/download/oracle_vbox_2016.asc /etc/apt/keyrings/virtualbox.gpg || true
	cyberdeck_ensure_apt_source virtualbox \
		download.virtualbox.org/virtualbox/debian \
		"Types: deb
URIs: https://download.virtualbox.org/virtualbox/debian
Suites: trixie
Components: contrib
Architectures: amd64
Signed-By: /etc/apt/keyrings/virtualbox.gpg"
	cyberdeck_chrome_apt_source
}
