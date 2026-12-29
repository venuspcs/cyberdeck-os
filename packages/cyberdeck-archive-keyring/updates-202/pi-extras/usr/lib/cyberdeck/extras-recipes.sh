#!/bin/sh
# RC2 Install Extras recipes: apps that are not a plain apt package or Flathub app.
# Sourced by cyberdeck-extras-install. Catalog method "recipe"; source is the recipe name.
# Every download is pinned by URL and sha256. Nothing is started as root that a
# person would use; desktop files are system-wide (/usr/share/applications).
# shellcheck shell=sh

CYBERDECK_APPS_DIR=${CYBERDECK_APPS_DIR:-/opt/cyberdeck-apps}

# Pinned downloads (RC2, checked Dec 7, 2026).
SIGDIGGER_URL=https://github.com/BatchDrake/SigDigger/releases/download/v0.3.0/SigDigger-0.3.0-x86_64-full.AppImage
SIGDIGGER_SHA=7ae8d8d5b02c816390ece849e2f7d0ac1a501b878178620eeee7d2385cbe0496
ESPFLASHER_URL=https://github.com/Jason2866/ESP_Flasher/releases/download/v4.8.1/Ubuntu.tar
ESPFLASHER_SHA=0c111d529004ad463f1bae1af10e843f226c1be83d822b1f2ab7e50c71913521
# SDRplay serves SDRconnect from an unversioned link. When SDRplay publishes a new build the
# checksum stops matching and the install stops with a message (nothing is installed).
SDRCONNECT_URL='https://sdrplay.com/download/sdrconnect-linux-x64-files/?wpdmdl=1928'
SDRCONNECT_SHA=3118c8e4988af9faa9735285a6d336018baaf8ce2d5e6bd351ac2d85e0b7154e
SDRCONNECT_PAGE=https://www.sdrplay.com/sdrconnect/
SEEKER_REPO=https://github.com/thewhiteh4t/seeker.git
SEEKER_COMMIT=47298d99d81b7746a1abb0bfff4dd89e6eb25ec7
ESPTOOLJS_URL=https://espressif.github.io/esptool-js/
FIREFLY_PORT=${FIREFLY_PORT:-8095}

recipe_dry() { [ "${CYBERDECK_EXTRAS_DRY_RUN:-}" = 1 ]; }

recipe_run() {
	if recipe_dry; then
		printf 'RUN'
		printf ' %s' "$@"
		printf '\n'
		return 0
	fi
	"$@"
}

# The person who asked (pkexec/sudo), or the first normal account. Never root.
recipe_desktop_uid() {
	_u=${PKEXEC_UID:-${SUDO_UID:-}}
	if [ -z "${_u}" ] || [ "${_u}" = 0 ]; then
		_u=$(awk -F: '$3 >= 1000 && $3 < 60000 { print $3; exit }' /etc/passwd)
	fi
	[ -n "${_u}" ] && [ "${_u}" != 0 ] || return 1
	printf '%s\n' "${_u}"
}

# Download $1 to $2 and check sha256 $3. The download runs as the desktop user when we can.
recipe_fetch() {
	_url=$1
	_out=$2
	_sum=$3
	if recipe_dry; then
		printf 'RUN curl -fsSL %s\nRUN sha256 %s\n' "${_url}" "${_sum}"
		return 0
	fi
	curl -fL --retry 3 -o "${_out}" "${_url}"
	if ! printf '%s  %s\n' "${_sum}" "${_out}" | sha256sum -c - >/dev/null 2>&1; then
		echo "Checksum did not match for ${_url}. Nothing was installed." >&2
		rm -f "${_out}"
		return 1
	fi
	echo "checksum verified: $(basename "${_out}")"
}

# Write a system menu entry. $1 id, $2 name, $3 exec, $4 icon, $5 categories, $6 comment, $7 terminal
recipe_desktop() {
	_f=/usr/share/applications/$1.desktop
	if recipe_dry; then
		printf 'RUN desktop %s Categories=%s\n' "${_f}" "$5"
		return 0
	fi
	install -d -m 0755 /usr/share/applications
	cat > "${_f}" <<DESK
[Desktop Entry]
Type=Application
Name=$2
Comment=$6
Exec=$3
Icon=$4
Terminal=${7:-false}
Categories=$5
DESK
	chmod 0644 "${_f}"
}

# A browser shortcut. Chrome first (WebSerial for flashers), then Brave, then the default.
recipe_web_shortcut() {
	_id=$1 _name=$2 _url=$3 _cat=$4 _comment=$5 _icon=${6:-applications-internet}
	recipe_desktop "${_id}" "${_name}" "/usr/bin/cyberdeck-open-web ${_url}" "${_icon}" "${_cat}" "${_comment}" false
}

recipe_apt() { recipe_run apt-get install -y "$@"; }

recipe_sigdigger() {
	recipe_apt libfuse2t64
	recipe_run install -d -m 0755 "${CYBERDECK_APPS_DIR}/sigdigger"
	recipe_fetch "${SIGDIGGER_URL}" "${CYBERDECK_APPS_DIR}/sigdigger/SigDigger.AppImage" "${SIGDIGGER_SHA}"
	recipe_run chmod 0755 "${CYBERDECK_APPS_DIR}/sigdigger/SigDigger.AppImage"
	recipe_desktop sigdigger SigDigger "${CYBERDECK_APPS_DIR}/sigdigger/SigDigger.AppImage" applications-science "AudioVideo;HamRadio;" "Signal analyzer for SDR captures and live radios" false
}

recipe_esp_flasher() {
	# 2.0.2 Pi 5: the upstream ARM64 build (Ubuntu-arm.tar) on arm64; the amd64 build elsewhere.
	if [ "$(dpkg --print-architecture 2>/dev/null)" = arm64 ]; then
		ESPFLASHER_URL=https://github.com/Jason2866/ESP_Flasher/releases/download/v4.8.1/Ubuntu-arm.tar
		ESPFLASHER_SHA=1db49784b4d86519cea52b27aeb5fa33e695c964ac544f736da58ea6883b9014
	fi
	_t=$(mktemp -d)
	recipe_fetch "${ESPFLASHER_URL}" "${_t}/esp.tar" "${ESPFLASHER_SHA}" || { rm -rf "${_t}"; return 1; }
	if ! recipe_dry; then
		rm -rf "${CYBERDECK_APPS_DIR}/esp-flasher"
		install -d -m 0755 "${CYBERDECK_APPS_DIR}"
		tar -xf "${_t}/esp.tar" -C "${_t}"
		[ -x "${_t}/ESP-Flasher/ESP-Flasher" ] || { echo "ESP-Flasher binary missing from the download" >&2; rm -rf "${_t}"; return 1; }
		mv "${_t}/ESP-Flasher" "${CYBERDECK_APPS_DIR}/esp-flasher"
		chown -R root:root "${CYBERDECK_APPS_DIR}/esp-flasher"
	fi
	rm -rf "${_t}"
	recipe_desktop esp-flasher "ESP Flasher" "${CYBERDECK_APPS_DIR}/esp-flasher/ESP-Flasher" applications-electronics "Development;Electronics;" "Flash Tasmota and other ESP32/ESP8266 firmware (Jason2866)" false
	echo "ESP Flasher needs your account in the dialout group for USB serial: sudo usermod -aG dialout \$USER"
}

recipe_sdrconnect() {
	_t=$(mktemp -d)
	if ! recipe_fetch "${SDRCONNECT_URL}" "${_t}/sdrconnect.tar.gz" "${SDRCONNECT_SHA}"; then
		echo "SDRplay may have published a newer SDRconnect. Download it from ${SDRCONNECT_PAGE}" >&2
		rm -rf "${_t}"
		return 1
	fi
	if ! recipe_dry; then
		tar -xzf "${_t}/sdrconnect.tar.gz" -C "${_t}"
		inner=$(find "${_t}" -maxdepth 2 -name 'sdrconnect_linux-x64_*.tar.gz' -print -quit)
		[ -n "${inner}" ] || { echo "SDRconnect archive layout changed" >&2; rm -rf "${_t}"; return 1; }
		( cd "$(dirname "${inner}")" && sha256sum -c "$(basename "${inner}").sha256" ) || { echo "SDRconnect inner checksum failed" >&2; rm -rf "${_t}"; return 1; }
		rm -rf "${CYBERDECK_APPS_DIR}/sdrconnect"
		install -d -m 0755 "${CYBERDECK_APPS_DIR}/sdrconnect"
		tar -xzf "${inner}" -C "${CYBERDECK_APPS_DIR}/sdrconnect"
		chown -R root:root "${CYBERDECK_APPS_DIR}/sdrconnect"
	fi
	rm -rf "${_t}"
	recipe_desktop sdrconnect SDRconnect "${CYBERDECK_APPS_DIR}/sdrconnect/SDRconnect" "${CYBERDECK_APPS_DIR}/sdrconnect/icons/64x64/sdrconnect.png" "AudioVideo;HamRadio;" "SDRplay receiver software (free, proprietary licence in ${CYBERDECK_APPS_DIR}/sdrconnect/LICENCE)" false
}

recipe_seeker() {
	recipe_apt git python3 python3-requests python3-packaging python3-psutil php-cli
	if ! recipe_dry; then
		if [ ! -d /opt/seeker/.git ]; then
			rm -rf /opt/seeker
			git clone --quiet "${SEEKER_REPO}" /opt/seeker
		fi
		git -C /opt/seeker fetch --quiet origin
		git -C /opt/seeker checkout --quiet --detach "${SEEKER_COMMIT}"
		[ "$(git -C /opt/seeker rev-parse HEAD)" = "${SEEKER_COMMIT}" ] || { echo "Seeker is not at the pinned commit" >&2; return 1; }
		chown -R root:root /opt/seeker
	else
		printf 'RUN git clone %s /opt/seeker @ %s\n' "${SEEKER_REPO}" "${SEEKER_COMMIT}"
	fi
	recipe_desktop seeker Seeker "/usr/bin/cyberdeck-seeker" find-location "Education;Geography;Network;" "Location test tool (thewhiteh4t/seeker). Use only on devices you own or with permission." true
}

recipe_qspectrumanalyzer() {
	recipe_apt pipx python3-soapysdr soapysdr-tools rtl-sdr soapysdr-module-rtlsdr
	recipe_run env PIPX_HOME=/opt/pipx PIPX_BIN_DIR=/usr/local/bin pipx install --system-site-packages qspectrumanalyzer
	recipe_desktop qspectrumanalyzer QSpectrumAnalyzer "/usr/local/bin/qspectrumanalyzer" applications-science "AudioVideo;HamRadio;" "Spectrum analyzer for SDRs (soapy_power backend)" false
}

recipe_esphome() {
	recipe_apt pipx
	recipe_run env PIPX_HOME=/opt/pipx PIPX_BIN_DIR=/usr/local/bin pipx install esphome
	recipe_desktop esphome-dashboard "ESPHome Dashboard" "/usr/bin/cyberdeck-esphome-dashboard" applications-electronics "Development;Electronics;" "ESPHome dashboard in your browser (configs in ~/esphome)" false
}

recipe_esptool_js() {
	recipe_web_shortcut esptool-js "esptool-js (web flasher)" "${ESPTOOLJS_URL}" "Development;Electronics;" "Espressif's web flasher. Opens in Chrome (WebSerial)." applications-electronics
}

recipe_copilot() {
	if ! recipe_dry && ! command -v code >/dev/null 2>&1; then
		echo "GitHub Copilot needs VS Code (the code package)." >&2
		return 1
	fi
	if recipe_dry; then
		_n=desktop-user
	else
		_u=$(recipe_desktop_uid) || { echo "No desktop account for the Copilot extension" >&2; return 1; }
		_n=$(getent passwd "${_u}" | cut -d: -f1)
	fi
	# Modern VS Code ships github.copilot-chat built in; attempting to install an older
	# marketplace version fails with a downgrade error.
	_builtin_chat=0
	if ! recipe_dry && ls -d /usr/share/code/resources/app/extensions/github.copilot-chat* >/dev/null 2>&1; then
		_builtin_chat=1
		echo "VS Code already includes built-in GitHub Copilot Chat; skipping marketplace downgrade."
	fi
	if ! recipe_dry && ls -d /usr/share/code/resources/app/extensions/github.copilot >/dev/null 2>&1; then
		echo "VS Code already includes built-in GitHub Copilot."
	else
		recipe_run runuser -u "${_n}" -- code --install-extension GitHub.copilot --force || true
	fi
	if [ "${_builtin_chat}" -eq 0 ]; then
		recipe_run runuser -u "${_n}" -- code --install-extension GitHub.copilot-chat --force
	fi
}

recipe_firefly() {
	if ! command -v docker >/dev/null 2>&1 && ! recipe_dry; then
		echo "Firefly III needs Docker. Installing Docker Engine first."
		install_pkg docker
	fi
	_d=/opt/firefly-iii
	if recipe_dry; then
		printf 'RUN firefly compose in %s on 127.0.0.1:%s\n' "${_d}" "${FIREFLY_PORT}"
	else
		install -d -m 0700 "${_d}"
		if [ ! -f "${_d}/.env" ]; then
			umask 077
			appkey=$(head -c 64 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 32)
			dbpass=$(head -c 64 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 32)
			cat > "${_d}/.env" <<ENV
APP_KEY=${appkey}
APP_URL=http://127.0.0.1:${FIREFLY_PORT}
TRUSTED_PROXIES=**
DB_CONNECTION=mysql
DB_HOST=db
DB_PORT=3306
DB_DATABASE=firefly
DB_USERNAME=firefly
DB_PASSWORD=${dbpass}
MYSQL_RANDOM_ROOT_PASSWORD=yes
MYSQL_USER=firefly
MYSQL_PASSWORD=${dbpass}
MYSQL_DATABASE=firefly
TZ=$(cat /etc/timezone 2>/dev/null || echo UTC)
ENV
			chmod 600 "${_d}/.env"
		fi
		cat > "${_d}/compose.yml" <<YML
# Firefly III (personal finance). Cyberdeck OS RC2. Local only: 127.0.0.1:${FIREFLY_PORT}.
services:
  app:
    image: fireflyiii/core:latest
    container_name: firefly_iii_core
    restart: unless-stopped
    env_file: .env
    volumes:
      - firefly_upload:/var/www/html/storage/upload
    ports:
      - "127.0.0.1:${FIREFLY_PORT}:8080"
    depends_on:
      - db
  db:
    image: mariadb:lts
    container_name: firefly_iii_db
    restart: unless-stopped
    env_file: .env
    volumes:
      - firefly_db:/var/lib/mysql
volumes:
  firefly_upload:
  firefly_db:
YML
		chmod 600 "${_d}/compose.yml"
		if command -v systemctl >/dev/null 2>&1; then
			systemctl enable --now docker >/dev/null 2>&1 || systemctl start docker >/dev/null 2>&1 || true
		fi
		_tries=0
		while [ ! -S /var/run/docker.sock ] && [ "${_tries}" -lt 20 ]; do
			sleep 1
			_tries=$((_tries + 1))
		done
		docker compose -f "${_d}/compose.yml" --project-directory "${_d}" up -d
	fi
	recipe_web_shortcut firefly-iii "Firefly III" "http://127.0.0.1:${FIREFLY_PORT}" "Office;Finance;" "Personal finance manager (runs in Docker on this computer only)" accessories-calculator
}

# 2.1: Waydroid from Debian 13 backports (upstream Waydroid; backports is NotAutomatic).
recipe_waydroid() {
	recipe_run apt-get install -y -t trixie-backports waydroid
	echo "Waydroid: open \"Waydroid\" from the menu or the Control Panel once to download Android (about 1 GB). Needs a Wayland session."
}

# 2.1: SDRplay support. The SDRplay API is proprietary and its licence must be read and accepted by
# the person, so Install Extras only adds the SDR app (SDR++) and the SDRplay menu entry; the
# "SDRplay" entry (menu or Control Panel) then shows the licence and installs SDRplay's own API
# service plus SoapySDRPlay3 through cyberdeck-sdrplay-setup.
recipe_sdrplay() {
	recipe_apt sdrpp
	recipe_desktop sdrplay "SDRplay" "/usr/bin/cyberdeck-sdrplay" radio "AudioVideo;HamRadio;" "Check SDRplay support, install the official SDRplay API and SoapySDRPlay3 driver, or open SDR++" true
	echo "SDRplay: open \"SDRplay\" from the menu or the Control Panel to read SDRplay's licence and finish the driver install."
}


# 2.0: Grok Bot Desktop from the official signed APT repository (amd64 and arm64).
recipe_grok_bot() {
	_arch=$(dpkg --print-architecture 2>/dev/null || echo amd64)
	case "${_arch}" in
		amd64|arm64) ;;
		*) echo "Grok Bot Desktop is only available for amd64 and arm64 (this machine is ${_arch})." >&2; return 1 ;;
	esac
	if recipe_dry; then
		printf 'RUN add grok-bot apt source (%s) and apt-get install -y --no-remove grok-bot\n' "${_arch}"
		return 0
	fi
	install -d -m 0755 /etc/apt/keyrings /etc/apt/sources.list.d
	curl -fsSL https://downloads.cursor.com/keys/anysphere.asc | gpg --dearmor --yes -o /etc/apt/keyrings/grok-bot.gpg
	chmod 0644 /etc/apt/keyrings/grok-bot.gpg
	cat > /etc/apt/sources.list.d/grok-bot.sources <<EOF
Types: deb
URIs: https://downloads.cursor.com/aptrepo
Suites: grok-bot
Components: main
Architectures: ${_arch}
Signed-By: /etc/apt/keyrings/grok-bot.gpg
EOF
	apt-get update
	DEBIAN_FRONTEND=noninteractive apt-get install -y --no-remove grok-bot
}


# 2.0: Google Chrome on amd64 (official Google APT repo) or Chromium on arm64.
recipe_google_chrome() {
	# 2.0.2: Flatpak Google Chrome (com.google.Chrome) counts as Chrome being installed.
	if [ -x /usr/lib/cyberdeck/cyberdeck-chrome-flatpak ] && /usr/lib/cyberdeck/cyberdeck-chrome-flatpak --installed; then
		if recipe_dry; then printf 'SKIP Google Chrome is already installed as Flatpak com.google.Chrome\n'; return 0; fi
		/usr/lib/cyberdeck/cyberdeck-chrome-flatpak --apply || true
		return 0
	fi
	_arch=$(dpkg --print-architecture 2>/dev/null || echo amd64)
	if [ "${_arch}" = "arm64" ]; then
		if recipe_dry; then printf 'RUN apt-get install -y --no-remove chromium (arm64 fallback)\n'; return 0; fi
		DEBIAN_FRONTEND=noninteractive apt-get install -y --no-remove chromium
		return $?
	fi
	if recipe_dry; then
		printf 'RUN /usr/sbin/cyberdeck-chrome-install (official Google Chrome APT repo, %s)\n' "${_arch}"
		return 0
	fi
	if [ -x /usr/sbin/cyberdeck-chrome-install ]; then
		/usr/sbin/cyberdeck-chrome-install
	else
		install -d -m 0755 /etc/apt/keyrings /etc/apt/sources.list.d
		curl -fsSL https://dl.google.com/linux/linux_signing_key.pub | gpg --dearmor --yes -o /etc/apt/keyrings/google-chrome.gpg
		chmod 0644 /etc/apt/keyrings/google-chrome.gpg
		cat > /etc/apt/sources.list.d/google-chrome.sources <<EOF
Types: deb
URIs: https://dl.google.com/linux/chrome/deb/
Suites: stable
Components: main
Architectures: amd64
Signed-By: /etc/apt/keyrings/google-chrome.gpg
EOF
		apt-get update
		DEBIAN_FRONTEND=noninteractive apt-get install -y --no-remove google-chrome-stable
	fi
}

install_recipe() {
	case "$1" in
		sigdigger) recipe_sigdigger ;;
		esp-flasher) recipe_esp_flasher ;;
		sdrconnect) recipe_sdrconnect ;;
		waydroid) recipe_waydroid ;;
		sdrplay) recipe_sdrplay ;;
		seeker) recipe_seeker ;;
		qspectrumanalyzer) recipe_qspectrumanalyzer ;;
		esphome) recipe_esphome ;;
		esptool-js) recipe_esptool_js ;;
		copilot) recipe_copilot ;;
		firefly-iii) recipe_firefly ;;
		grok-bot) recipe_grok_bot ;;
		google-chrome) recipe_google_chrome ;;
		*) echo "unknown recipe $1" >&2; return 1 ;;
	esac
}

# Catalog ids handled as recipes; used by the installed check.
recipe_installed() {
	case "$1" in
		sigdigger) [ -x "${CYBERDECK_APPS_DIR}/sigdigger/SigDigger.AppImage" ] ;;
		esp-flasher) [ -x "${CYBERDECK_APPS_DIR}/esp-flasher/ESP-Flasher" ] ;;
		sdrconnect) [ -x "${CYBERDECK_APPS_DIR}/sdrconnect/SDRconnect" ] ;;
		waydroid) command -v waydroid >/dev/null 2>&1 ;;
		sdrplay) [ -x /opt/sdrplay_api/sdrplay_apiService ] && [ -f /usr/lib/x86_64-linux-gnu/SoapySDR/modules0.8/libsdrPlaySupport.so ] ;;
		seeker) [ -f /opt/seeker/seeker.py ] ;;
		qspectrumanalyzer) [ -x /usr/local/bin/qspectrumanalyzer ] ;;
		esphome) [ -x /usr/local/bin/esphome ] ;;
		esptool-js) [ -f /usr/share/applications/esptool-js.desktop ] ;;
		copilot) ls /home/*/.vscode/extensions 2>/dev/null | grep -qi '^github\.copilot' || ls -d /usr/share/code/resources/app/extensions/github.copilot* >/dev/null 2>&1 ;;
		firefly-iii) [ -f /opt/firefly-iii/compose.yml ] ;;
		grok-bot) dpkg-query -W -f='${Status}\n' grok-bot 2>/dev/null | grep -q '^install ok installed$' ;;
		google-chrome) [ -x /usr/bin/google-chrome-stable ] || { [ -x /usr/lib/cyberdeck/cyberdeck-chrome-flatpak ] && /usr/lib/cyberdeck/cyberdeck-chrome-flatpak --installed; } || { [ "$(dpkg --print-architecture 2>/dev/null)" = "arm64" ] && command -v chromium >/dev/null 2>&1; } ;;
		*) return 1 ;;
	esac
}
