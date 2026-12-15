#!/bin/bash
# Cyberdeck OS RC1.1 -> RC1.2 in-place upgrade (private test build).
# Real hardware: UNTESTED.
#
#   sudo bash rc1.2-inplace.sh              run the upgrade
#   bash rc1.2-inplace.sh --dry-run         show the plan for this machine, change nothing (no root)
#   sudo bash rc1.2-inplace.sh --no-kernel  everything except the kernel change
#   sudo bash rc1.2-inplace.sh --no-mok     do not ask about the Secure Boot key at the end
#   sudo bash rc1.2-inplace.sh --rollback   undo the kernel change and put the old files back
#   bash rc1.2-inplace.sh --help
#
# What it does, in order (safe to run again; log: /var/log/cyberdeck-rc1.2-upgrade.log):
#   1. Checks this is a Cyberdeck OS rc1 / rc1.1 install (Debian 13, amd64).
#   2. Relabels the system rc1.2. Originals are kept in /var/backups/cyberdeck-rc1.2/.
#   3. Installs the RC1.2 fixed Install Extras scripts and the hardware check tool
#      (originals backed up), and the Conky HUD scripts.
#   4. One-time repair of what broke Install Extras on RC1.1: removes the stale
#      file:/run/live/medium apt source, creates /usr/share/man/man1..8, makes apt wait for
#      the dpkg lock, installs desktop-file-utils, installs conky-all if /usr/bin/conky is
#      missing (Lite RC1.1 shipped the HUD scripts without the package), then runs
#      `dpkg --configure -a` and `apt-get -f install`.
#   5. Hardware check (the same tool new installs use): detects GPU, CPU, laptop, Wi-Fi/
#      Bluetooth, touchscreen; installs the matching microcode, only the firmware that
#      hardware needs, the NVIDIA driver and a prime-run helper where relevant; and picks
#      the kernel: the Debian 13 backports 7.3.x kernel as default unless this machine
#      cannot run it, with 6.12 kept as the GRUB fallback. Safety gate: every DKMS module
#      installed now (NVIDIA, VirtualBox) must build on 7.3 or the 7.3 kernel is removed
#      again. Debian's signed kernel only. Never reboots.
#   6. Re-runs the Install Extras that failed on RC1.1 (from /var/lib/cyberdeck/extras-pending
#      and the extras install log) and clears extras-pending when they are all in. The testing
#      warning answer (ack=yes) and Artex (artex=yes) are read from installer-extras.conf on
#      both editions. An installed AIME is refreshed to the newest release.
#   7. Artex repair (only if Artex is installed): fixes ARTEX_BIND_ADDR, ships the new start
#      script and service, installs Docker + compose + buildx and Ollama, restarts Artex.
#   8. Removes --user copies of extras Flatpaks that also exist system-wide (data is kept).
#   9. Base apps: enables the Chrome timer and installs Chrome and Grok Bot if missing.
#  10. Secure Boot key: the one interactive moment, last, on the terminal (skip: --no-mok).
#  The catalog Install Extras reads now also lists every app Full has (nothing is installed
#  for that). Never reboots.
#
# It does NOT touch the Calamares installer (new installs only), partitions, LUKS, your
# files, shim or the GRUB boot loader packages.
set -u
export DEBIAN_FRONTEND=noninteractive
export PATH=/usr/sbin:/usr/bin:/sbin:/bin

NEW_VERSION_ID=rc1.2
BACKUP=/var/backups/cyberdeck-rc1.2
LOG=/var/log/cyberdeck-rc1.2-upgrade.log
PIN=/etc/apt/preferences.d/00-cyberdeck-kernel-backports
STATE=/var/lib/cyberdeck

DRY=0; ROLLBACK=0; NOKERNEL=0; NOMOK=0
for arg in "$@"; do
	case "${arg}" in
		--dry-run|-n) DRY=1 ;;
		--rollback) ROLLBACK=1 ;;
		--no-kernel) NOKERNEL=1 ;;
		--no-mok) NOMOK=1 ;;
		--help|-h) sed -n '2,42p' "$0"; exit 0 ;;
		*) echo "Unknown option: ${arg} (see --help)" >&2; exit 2 ;;
	esac
done

if [ "${DRY}" = 0 ] && [ "$(id -u)" -ne 0 ]; then
	echo "Run this with sudo:   sudo bash $0" >&2
	echo "Or preview it:        bash $0 --dry-run" >&2
	exit 1
fi
if [ "${DRY}" = 0 ]; then
	mkdir -p "$(dirname "${LOG}")"
	exec > >(tee -a "${LOG}") 2>&1
	chmod 0644 "${LOG}" 2>/dev/null || true
fi

STEPNO=0
step() { STEPNO=$((STEPNO + 1)); echo; echo "==== Step ${STEPNO}: $* ===="; }
note() { echo "  - $*"; }
warn() { echo "  ! $*"; }
plan() { echo "  would: $*"; }
die() { echo; echo "STOPPED: $*" >&2; echo "Nothing was left half-done unless the text above says so. Log: ${LOG}" >&2; exit 1; }
installed_pkg() { [ "$(dpkg-query -W -f='${Status}' "$1" 2>/dev/null)" = "install ok installed" ]; }
installed_kernels() {
	dpkg-query -W -f='${Package} ${Status}\n' 'linux-image-[0-9]*' 2>/dev/null \
		| awk '$NF == "installed" && $2 == "install" { sub(/^linux-image-/, "", $1); print $1 }' | sort -V -r
}

# ---------------------------------------------------------------- payload
# The fixed RC1.2 files travel inside this script (tar.gz, base64, after the marker line).
PAYDIR=$(mktemp -d)
trap 'rm -rf "${PAYDIR}"' EXIT
extract_payload() {
	sed -n '/^__CYBERDECK_PAYLOAD__$/,$p' "$0" | sed '1d' | base64 -d | tar -xzf - -C "${PAYDIR}" \
		|| die "the payload inside this script is damaged (re-download it and check the sha256)."
}
extract_payload
HW=${PAYDIR}/usr/sbin/cyberdeck-hwcheck

echo "Cyberdeck OS RC1.2 in-place upgrade on $(hostname), $(date)"
[ "${DRY}" = 1 ] && echo "DRY RUN: nothing will be changed."
echo "Running kernel: $(uname -r)    Real hardware: UNTESTED"

# ---------------------------------------------------------------- rollback
if [ "${ROLLBACK}" = 1 ]; then
	step "Undo the kernel change"
	running=$(uname -r)
	case "${running}" in
		7.*|*bpo*) die "you are running ${running}. Reboot into the 6.12 entry in the GRUB menu first, then run --rollback." ;;
	esac
	metas=""
	for m in linux-image-amd64 linux-headers-amd64; do installed_pkg "${m}" && metas="${metas} ${m}"; done
	for k in $(installed_kernels); do
		case "${k}" in
			6.12.*) ;;
			*) note "removing kernel ${k}"
			   apt-get purge -y "linux-image-${k}" "linux-headers-${k}" "linux-binary-${k}" "linux-modules-${k}" "linux-base-${k}" 2>&1 | tail -n 2 ;;
		esac
	done
	rm -f "${PIN}" "${STATE}/hwcheck-pending"
	# purging the 7.x kernel also removes the metapackages that pointed at it: put them back on 6.12
	for m in ${metas}; do installed_pkg "${m}" || apt-get install -y "${m}" 2>&1 | tail -n 1; done
	for m in linux-image-amd64 linux-headers-amd64; do
		if dpkg-query -W -f='${Version}' "${m}" 2>/dev/null | grep -q bpo; then
			apt-get install -y --allow-downgrades "${m}" 2>&1 | tail -n 2
		fi
	done
	/usr/sbin/cyberdeck-kernel-boot-clean 2>/dev/null || true
	update-grub 2>&1 | tail -n 3
	echo; echo "Kernel rolled back to 6.12. Other changes (labels, Install Extras fixes) were kept; originals of replaced files are in ${BACKUP}/files."
	exit 0
fi

# ---------------------------------------------------------------- checks
step "Check this machine is Cyberdeck OS rc1 / rc1.1"
[ -f /etc/os-release ] || die "no /etc/os-release"
OSID=$(sed -n 's/^ID=//p' /etc/os-release | tr -d '"')
VID=$(sed -n 's/^VERSION_ID=//p' /etc/os-release | tr -d '"')
CODENAME=$(sed -n 's/^VERSION_CODENAME=//p' /etc/os-release | tr -d '"')
echo "  ID=${OSID} VERSION_ID=${VID} codename=${CODENAME} arch=$(dpkg --print-architecture)"
[ "${OSID}" = cyberdeck ] || die "this is not Cyberdeck OS (ID=${OSID})."
[ "$(dpkg --print-architecture)" = amd64 ] || die "this upgrade is for amd64 only."
[ "${CODENAME}" = trixie ] || die "this is not a Debian 13 (trixie) base."
case "${VID}" in
	rc1) note "rc1 / rc1.1 install (RC1.1 images still label themselves rc1). Expected starting point." ;;
	rc1.2) note "already labeled rc1.2. This run applies whatever is still missing." ;;
	*) die "VERSION_ID is '${VID}'. This upgrade is for RC1.1 (labeled rc1). Stopping." ;;
esac
boot_free=$(df -Pm /boot | awk 'NR==2 { print $4 }')
root_free=$(df -Pm / | awk 'NR==2 { print $4 }')
echo "  free space: /boot ${boot_free} MB, / ${root_free} MB"
if [ "${DRY}" = 0 ]; then
	[ "${boot_free}" -ge 250 ] || die "/boot has ${boot_free} MB free; need 250 MB."
	[ "${root_free}" -ge 2000 ] || die "/ has ${root_free} MB free; need 2000 MB."
	waited=0
	while fuser /var/lib/dpkg/lock-frontend /var/lib/apt/lists/lock >/dev/null 2>&1; do
		[ "${waited}" -ge 600 ] && die "another package program kept the apt/dpkg lock for 10 minutes. Close Discover/apt and try again."
		[ "${waited}" = 0 ] && note "another package program is running; waiting for it (up to 10 minutes)"
		sleep 5; waited=$((waited + 5))
	done
fi
if command -v mokutil >/dev/null 2>&1; then echo "  Secure Boot: $(mokutil --sb-state 2>&1 | head -n1)"; fi
echo "  installed kernels: $(echo $(installed_kernels))"

# ---------------------------------------------------------------- 1 labels
step "Relabel the system as Release Candidate 1.2"
relabel() {
	f=$1
	[ -f "${f}" ] || return 0
	real=$(readlink -f "${f}")
	[ -f "${real}" ] || return 0
	tmp=$(mktemp)
	sed -e 's/Release Candidate 1\([^.0-9]\|$\)/Release Candidate 1.2\1/g' \
	    -e 's/^VERSION_ID=rc1$/VERSION_ID=rc1.2/' \
	    -e 's/^VARIANT_ID=rc1$/VARIANT_ID=rc1.2/' \
	    -e 's/^BUILD_ID=rc1$/BUILD_ID=rc1.2/' \
	    -e 's/^DISTRIB_RELEASE=rc1$/DISTRIB_RELEASE=rc1.2/' \
	    -e 's/\bRC1\([^.0-9A-Za-z]\|$\)/RC1.2\1/g' \
	    "${real}" > "${tmp}"
	if cmp -s "${tmp}" "${real}"; then rm -f "${tmp}"; return 0; fi
	if [ "${DRY}" = 1 ]; then plan "relabel ${real}"; rm -f "${tmp}"; return 0; fi
	dest="${BACKUP}/files${real}"
	if [ ! -e "${dest}" ]; then mkdir -p "$(dirname "${dest}")"; cp -a "${real}" "${dest}"; fi
	cat "${tmp}" > "${real}"; rm -f "${tmp}"
	note "relabeled ${real}"
}
for f in /usr/lib/os-release /etc/lsb-release /etc/issue /etc/issue.net /etc/motd \
	/etc/xdg/kcm-about-distrorc /etc/xdg/plasma-welcomerc \
	/usr/share/plymouth/themes/cyberdeck/cyberdeck.plymouth /usr/share/plymouth/themes/cyberdeck/cyberdeck.script \
	/usr/share/grub/themes/cyberdeck/theme.txt /usr/share/grub/themes/cyberdeck/optional/theme.txt \
	/etc/calamares/branding/cyberdeck/branding.desc /etc/calamares/branding/cyberdeck/show.qml; do
	relabel "${f}"
done
if [ "${DRY}" = 0 ] && [ -d /etc/cyberdeck ]; then
	cat > /etc/cyberdeck/version <<VEOF
CYBERDECK_VERSION="Release Candidate 1.2"
CYBERDECK_VERSION_ID=rc1.2
CYBERDECK_BUILD=rc1.2-inplace
CYBERDECK_UPGRADED_FROM=${VID}
CYBERDECK_UPGRADED_AT="$(date -Is)"
VEOF
	chmod 0644 /etc/cyberdeck/version
fi
[ "${DRY}" = 1 ] || echo "  now: $(sed -n 's/^PRETTY_NAME=//p' /etc/os-release | tr -d '"')"

# ---------------------------------------------------------------- 2 files
step "Install the RC1.2 Install Extras fixes and the hardware check"
install_file() {
	rel=$1; mode=$2
	src=${PAYDIR}/${rel}; dest=/${rel}
	if [ -f "${dest}" ] && cmp -s "${src}" "${dest}"; then note "${dest}: already RC1.2"; return 0; fi
	if [ "${DRY}" = 1 ]; then plan "install ${dest}"; return 0; fi
	if [ -f "${dest}" ] && [ ! -e "${BACKUP}/files${dest}" ]; then mkdir -p "$(dirname "${BACKUP}/files${dest}")"; cp -a "${dest}" "${BACKUP}/files${dest}"; fi
	install -D -m "${mode}" "${src}" "${dest}"
	note "installed ${dest}"
}
install_file usr/lib/cyberdeck/apt-repair.sh 0644
install_file usr/sbin/cyberdeck-extras-install 0755
install_file usr/sbin/cyberdeck-extras 0755
install_file usr/sbin/cyberdeck-ai-tools 0755
install_file usr/sbin/cyberdeck-artex-install 0755
install_file usr/share/cyberdeck/extras-catalog.txt 0644
install_file usr/lib/cyberdeck/cyberdeck-catalog.sh 0644
install_file usr/bin/cyberdeck-extras-gui 0755
install_file usr/share/cyberdeck/meshtastic.sources 0644
install_file usr/share/cyberdeck/meshtastic-archive-keyring.gpg 0644
install_file usr/sbin/cyberdeck-artex-start 0755
install_file usr/lib/systemd/system/cyberdeck-artex.service 0644
install_file usr/sbin/cyberdeck-ollama-install 0755
install_file usr/lib/cyberdeck/apt-source.sh 0644
install_file usr/sbin/cyberdeck-chrome-install 0755
install_file etc/systemd/system/cyberdeck-chrome.service 0644
install_file etc/systemd/system/cyberdeck-chrome.timer 0644
install_file usr/sbin/cyberdeck-secureboot-sign 0755
install_file usr/share/applications/cyberdeck-secureboot-sign.desktop 0644
install_file usr/sbin/cyberdeck-hwcheck 0755
install_file usr/share/cyberdeck/nvidia-kernel-policy 0644
install_file etc/systemd/system/cyberdeck-hwcheck.service 0644
install_file etc/apt/apt.conf.d/90cyberdeck-lock-timeout 0644
install_file usr/bin/cyberdeck-conky-session 0755
install_file usr/bin/cyberdeck-conky-toggle 0755
if [ "${DRY}" = 0 ]; then
	systemctl daemon-reload 2>/dev/null || true
	systemctl enable cyberdeck-hwcheck.service >/dev/null 2>&1 || true
fi

# ---------------------------------------------------------------- 3 repair
step "One-time repair for Install Extras (apt sources, man pages, dpkg state)"
if [ "${DRY}" = 1 ]; then
	plan "remove any file:/run/live/medium apt source"
	plan "create /usr/share/man/man1..8"
	plan "install desktop-file-utils if update-desktop-database is missing"
	plan "install conky-all if /usr/bin/conky is missing"
	plan "dpkg --configure -a ; apt-get -f install"
else
	# shellcheck disable=SC1091
	. "${PAYDIR}/usr/lib/cyberdeck/apt-repair.sh"
	cyberdeck_apt_prepare | sed 's/^/  - /'
	apt-get update 2>&1 | tail -n 3 | sed 's/^/    /' || true
	cyberdeck_ensure_desktop_file_utils 2>&1 | sed 's/^/  - /'
	if [ -x /usr/bin/conky ]; then
		note "conky is already installed"
	elif apt-get install -y conky-all; then
		note "installed conky-all"
	else
		warn "conky-all did not install; the status HUD will stay off until it is installed"
	fi
	cyberdeck_apt_finish 2>&1 | tail -n 6 | sed 's/^/    /'
	if dpkg --audit | grep -q .; then warn "dpkg still reports problems:"; dpkg --audit | sed 's/^/    /'; else note "dpkg state is clean"; fi
fi

# ---------------------------------------------------------------- 4 hardware
step "Hardware check (GPU, CPU, firmware, kernel)"
if [ "${DRY}" = 1 ]; then
	echo "  what this machine looks like and what would be chosen:"
	"${HW}" --detect | sed 's/^/    /'
	"${HW}" --plan | sed 's/^/    /'
	note "the kernel part only runs on a real run, with the DKMS safety gate"
else
	hwargs=""
	[ "${NOKERNEL}" = 1 ] && hwargs="--no-kernel"
	# shellcheck disable=SC2086
	/usr/sbin/cyberdeck-hwcheck ${hwargs} 2>&1 | sed 's/^/    /'
	[ "${PIPESTATUS[0]}" = 0 ] || warn "the hardware check stopped with an error; see /var/log/cyberdeck-hwcheck.log. Nothing else was affected."
	echo "  summary: $(cat /etc/cyberdeck/hwcheck-summary.txt 2>/dev/null)"
	echo "  full log: /var/log/cyberdeck-hwcheck.log"
fi

# ---------------------------------------------------------------- 5 extras
step "Finish the Install Extras that failed on RC1.1"
EXTRAS_LOG=/var/log/cyberdeck-extras-install.log
PENDING=${STATE}/extras-pending
ids=""
[ -s "${PENDING}" ] && ids=$(tr ',\n' '  ' < "${PENDING}" | awk '{$1=$1; print}')
if [ -z "${ids}" ] && [ -f "${EXTRAS_LOG}" ]; then
	# FAILED entries with no later "installed <name>"
	ids=$(awk '/^FAILED [A-Za-z0-9_.+-]+:/ { n=$2; sub(":", "", n); failed[n]=NR } /^installed / { ok[$2]=NR }
		END { for (n in failed) if (!(n in ok) || ok[n] < failed[n]) print n }' "${EXTRAS_LOG}" | sort | tr '\n' ' ')
fi
# The installer's answers (/etc/cyberdeck/installer-extras.conf, same file on Lite and Full):
# ack=yes is the accepted testing warning, artex=yes means Artex was chosen.
CONF=/etc/cyberdeck/installer-extras.conf
confval() { awk -F= -v k="$1" '$1 == k { print $2; exit }' "${CONF}" 2>/dev/null; }
ACK=0
{ [ "$(confval ack)" = yes ] || [ -e "${STATE}/artex-ack" ]; } && ACK=1
if [ "$(confval artex)" = yes ] && [ ! -x /usr/bin/cyberdeck-artex-open ]; then
	if [ "${ACK}" = 1 ]; then
		case " ${ids} " in *" artex "*) ;; *) ids="${ids} artex"; ids=${ids# } ;; esac
	else
		warn "Artex was chosen in the installer but the testing warning was never accepted; open Install Extras to accept it and install Artex"
	fi
fi
# AIME: RC1.1 installed 1.0.9 although 1.0.10 was published. Refresh it to the newest release.
if flatpak info --system io.github.venuspcs.AIME >/dev/null 2>&1; then
	case " ${ids} " in *" aime "*) ;; *) ids="${ids} aime"; ids=${ids# } ;; esac
fi
if [ -z "${ids}" ]; then
	note "no failed or pending extras found"
elif [ "${DRY}" = 1 ]; then
	plan "install again: ${ids}"
elif ! curl -fsS --max-time 20 -o /dev/null https://deb.debian.org/debian/; then
	warn "no network: the extras (${ids}) stay pending; the extras timer or Install Extras will finish them"
else
	note "installing: ${ids}"
	ackflag=""
	[ "${ACK}" = 1 ] && ackflag="--i-acknowledge"
	# shellcheck disable=SC2086
	out=$(CYBERDECK_EXTRAS_SCOPE=system /usr/sbin/cyberdeck-extras-install ${ids} ${ackflag} </dev/null 2>&1); rc=$?
	printf '%s\n' "${out}" | tail -n 25 | sed 's/^/    /'
	still=$(printf '%s\n' "${out}" | sed -n 's/^Some extras did not install: *//p' | tail -n1)
	if [ "${rc}" = 0 ]; then
		rm -f "${PENDING}"
		note "all extras are installed; extras-pending cleared"
	else
		if [ -n "${still}" ]; then
			printf '%s\n' ${still} > "${PENDING}"
			warn "still not installed: ${still} (left in extras-pending; details in ${EXTRAS_LOG})"
		else
			warn "the extras installer stopped early; extras-pending was left as it was (details in ${EXTRAS_LOG})"
		fi
	fi
fi

# ---------------------------------------------------------------- artex
# RC1.1 wrote ARTEX_BIND_ADDR=127.0.0.1:8787 (the compose file wants the IP only), preferred
# `podman compose` (no usable socket), and Lite has no Docker or running Ollama. Repair all
# of that when Artex was installed here. The image build can take many minutes, so the
# service is started in the background; follow it with: journalctl -fu cyberdeck-artex
step "Artex repair (only if Artex is installed)"
if [ ! -e "${STATE}/artex-ack" ] && [ ! -d /opt/artex ]; then
	note "Artex is not installed here; nothing to do"
elif [ "${DRY}" = 1 ]; then
	plan "fix ARTEX_BIND_ADDR in /opt/artex/.env, install the new start script and service, install Docker + the compose plugin and Ollama if missing, start them"
elif ! curl -fsS --max-time 20 -o /dev/null https://deb.debian.org/debian/; then
	warn "no network: Artex was not repaired; run this upgrade again online"
else
	if [ -f /opt/artex/.env ] && grep -q '^ARTEX_BIND_ADDR=127.0.0.1:8787$' /opt/artex/.env; then
		sed -i 's/^ARTEX_BIND_ADDR=127.0.0.1:8787$/ARTEX_BIND_ADDR=127.0.0.1/' /opt/artex/.env
		note "fixed ARTEX_BIND_ADDR in /opt/artex/.env"
	fi
	if ! { command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1 && docker buildx version >/dev/null 2>&1; }; then
		note "installing Docker Engine, the compose plugin and buildx"
		apt-get update >/dev/null 2>&1 || true
		apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin docker-buildx-plugin 2>&1 | tail -n 3 | sed 's/^/    /'
	fi
	systemctl daemon-reload 2>/dev/null || true
	systemctl enable --now docker.service >/dev/null 2>&1 && note "docker.service is running" || warn "docker.service did not start"
	if [ -x /usr/bin/ollama ] && systemctl is-active --quiet ollama.service; then
		note "Ollama is already running"
	else
		/usr/sbin/cyberdeck-ollama-install 2>&1 | tail -n 3 | sed 's/^/    /'
	fi
	if [ -f /opt/artex/docker-compose.yml ]; then
		systemctl enable cyberdeck-artex.service >/dev/null 2>&1 || true
		systemctl reset-failed cyberdeck-artex.service 2>/dev/null || true
		systemctl restart --no-block cyberdeck-artex.service && note "Artex is starting in the background (first start builds images)"
	else
		warn "/opt/artex is missing; run: sudo cyberdeck-extras-install artex --i-acknowledge"
	fi
fi

# ---------------------------------------------------------------- flatpak duplicates
# RC1.1 installed many Flatpaks twice: system-wide (first boot) and again with --user (Install
# Extras). From RC1.2 extras are system-wide only. Remove the --user copy of a cataloged
# extras app when the system copy exists. Settings and saves (~/.var/app) are kept, and apps
# that are only installed for the user are left alone.
extras_flatpak_ids() {
	for c in "${PAYDIR}/usr/share/cyberdeck/extras-catalog.txt" /usr/share/cyberdeck/extras-catalog.txt; do
		[ -f "${c}" ] && awk -F'\t' '$4 == "flatpak" || $4 == "aime-flatpak" { print $5 }' "${c}"
	done | awk 'NF && $0 !~ /[ \/]/' | sort -u
}
dedupe_flatpaks() { # prints one line per removed duplicate
	command -v flatpak >/dev/null 2>&1 || return 0
	ids=$(extras_flatpak_ids)
	awk -F: '$3 >= 1000 && $3 < 65534 && $6 != "" { print $1 " " $6 }' "${CYBERDECK_PASSWD:-/etc/passwd}" | while read -r u h; do
		[ -d "${h}" ] || continue
		for id in ${ids}; do
			flatpak info --system "${id}" >/dev/null 2>&1 || continue
			runuser -u "${u}" -- env HOME="${h}" flatpak info --user "${id}" >/dev/null 2>&1 || continue
			if [ "${DRY}" = 1 ]; then echo "would remove ${u}'s duplicate ${id}"; continue; fi
			if runuser -u "${u}" -- env HOME="${h}" flatpak uninstall --user -y --noninteractive "${id}" >/dev/null 2>&1; then
				echo "removed ${u}'s duplicate ${id} (the system copy is kept)"
			else
				echo "could not remove ${u}'s duplicate ${id}"
			fi
		done
	done
}
step "Remove duplicate user Flatpaks (keep the system copy)"
if [ "${DRY}" = 1 ]; then plan "remove --user copies of extras Flatpaks that also exist system-wide"; fi
dups=$(dedupe_flatpaks 2>/dev/null)
if [ -n "${dups}" ]; then printf '%s\n' "${dups}" | sed 's/^/  - /'; else note "no duplicate Flatpaks"; fi

# ---------------------------------------------------------------- base apps
# Lite is a smaller download, not a smaller feature set. RC1.1 Lite never enabled the Chrome
# timer and its package list had no Grok Bot, so both were missing.
step "Base apps: Chrome and Grok Bot (and the Conky HUD, installed in the repair step)"
if [ "${DRY}" = 1 ]; then
	plan "enable and start cyberdeck-chrome.timer; install Google Chrome if it is missing"
	plan "install grok-bot from its apt repository if it is missing"
elif ! curl -fsS --max-time 20 -o /dev/null https://deb.debian.org/debian/; then
	systemctl enable --now cyberdeck-chrome.timer >/dev/null 2>&1 || true
	warn "no network: Chrome will install by itself when the machine is online (timer is on); Grok Bot was not installed: run this upgrade again online"
else
	systemctl daemon-reload 2>/dev/null || true
	# Enable now, start the timer AFTER the installs below: starting it fires the Chrome service
	# at once (its boot delay has long passed) and that would hold the apt lock against us.
	systemctl enable cyberdeck-chrome.timer >/dev/null 2>&1 || warn "could not enable cyberdeck-chrome.timer"
	if [ -x /usr/bin/google-chrome-stable ]; then
		note "Google Chrome is already installed"
	else
		note "installing Google Chrome"
		/usr/sbin/cyberdeck-chrome-install 2>&1 | tail -n 5 | sed 's/^/    /'
		[ -x /usr/bin/google-chrome-stable ] && note "installed Google Chrome" || warn "Chrome did not install now; the timer will retry daily"
	fi
	if installed_pkg grok-bot; then
		note "grok-bot is already installed (you can delete the AppImage copy)"
	else
		note "installing Grok Bot"
		# shellcheck disable=SC1091
		. /usr/lib/cyberdeck/apt-source.sh
		command -v gpg >/dev/null 2>&1 || apt-get install -y gnupg 2>&1 | tail -n 1 | sed 's/^/    /'
		if cyberdeck_grok_bot_apt_source && apt-get update >/dev/null 2>&1 && apt-get install -y grok-bot 2>&1 | tail -n 3 | sed 's/^/    /' && installed_pkg grok-bot; then
			note "installed grok-bot"
		else
			warn "grok-bot did not install; run: sudo apt-get install grok-bot"
		fi
	fi
	if [ -f "/opt/Grok Bot/chrome-sandbox" ]; then
		chown root:root "/opt/Grok Bot/chrome-sandbox"; chmod 4755 "/opt/Grok Bot/chrome-sandbox"
	fi
	if systemctl start cyberdeck-chrome.timer >/dev/null 2>&1; then
		note "Chrome timer is on and running: $(systemctl list-timers cyberdeck-chrome.timer --no-legend 2>/dev/null | wc -l) timer listed"
	else
		warn "could not start cyberdeck-chrome.timer"
	fi
fi

# ---------------------------------------------------------------- Secure Boot key
# VirtualBox (and NVIDIA modules) are signed with a key made on this computer. With Secure
# Boot on, that key must be enrolled once. mokutil asks for a one-time password, so this is
# the ONE interactive moment of the upgrade: last, on its own, and written to the terminal
# (never inside a pipe, where the prompt used to be invisible and the upgrade hung).
step "Secure Boot key (only if this computer needs it)"
SB=/usr/sbin/cyberdeck-secureboot-sign
MOK_TODO=""
if [ "${DRY}" = 1 ]; then
	plan "check whether a Secure Boot signing key is waiting to be enrolled (asks for a one-time password only then)"
elif [ ! -x "${SB}" ] || [ ! -f /var/lib/cyberdeck/mok/MOK.der ]; then
	note "no VirtualBox/NVIDIA signing key on this computer; nothing to enroll"
else
	mst=$("${SB}" --status 2>/dev/null || echo needed)
	case "${mst}" in
		not-needed) note "Secure Boot is off here; nothing to enroll" ;;
		enrolled) note "the signing key is already enrolled" ;;
		pending) note "the key is already queued; just restart and use the blue MokManager screen"; MOK_TODO=pending ;;
		*)
			if [ "${NOMOK}" = 1 ]; then
				note "skipped (--no-mok)"; MOK_TODO=later
			elif ! ( : </dev/tty ) 2>/dev/null; then
				note "no terminal is attached, so the password question was not asked"; MOK_TODO=later
			else
				note "asking now (about one minute). Follow the steps on screen."
				if timeout --foreground 900 "${SB}" --enroll </dev/tty >/dev/tty 2>&1; then
					MOK_TODO=pending
				else
					warn "the key was not queued (no password entered, or it timed out)"; MOK_TODO=later
				fi
			fi
			;;
	esac
fi

step "Done"
echo "  RC1.2 upgrade finished. Log: ${LOG}"
echo "  Install Extras now also lists every app Full has (group Full-edition, and 'Everything in Full' at the top). Nothing was installed for that; pick what you want."
echo "  Reboot to use the new kernel (if one was installed). The GRUB menu keeps the 6.12 entry as the fallback."
echo "  To undo the kernel change:  sudo bash $0 --rollback"
case "${MOK_TODO:-}" in
	pending) echo "  Secure Boot: after the restart a blue screen appears. Choose Enroll MOK, Continue, Yes, type the one-time password, Reboot." ;;
	later) echo "  Secure Boot (only matters for VirtualBox): to finish later run  sudo cyberdeck-secureboot-sign --enroll" ;;
esac
exit 0
__CYBERDECK_PAYLOAD__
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
G5PetHJL9EczhzgCfqPZx9xUcjW5AC2lUhK0iQ5dRVin8XCz+x5MB1FGLoZAIpswBR2MuUumvVV7
yP7vX8itFCuYMQUug9WoO/Ep2IQ7g+75FYxOWWSMiDJIFL8MutlxR9tIPknQSJfMN5AoQWxDIMES
cYnOkha0OuhXLcLWf4O+BNn23xH/mJUE+Wb72MP/Z2Kiksz/cfw4/Llj//0EfL7nyU+9e+2F92w+
6XPv+o/fOf4dz/If/YOfe+740Yb78ftee8+DT/+BH3vJ7/zH9W+s/eUzX/m5P/mvn/v9hSd/zj/v
fOEvHP2ar/Wf+aGnf8Yfve2//ssvPnXiWx940Rf3jv/oH59a+KlL9t/33hz89w+sfsH3997w5k43
eO7cjeefWnzGvc//is7Vr5gv/8Q/L37Oo83v/L5nXfd/aPPRjz1n6du/5Q9f/dad7/mT1Ut/8cIX
P/d5H/jnxw7f/cWF5/zyn//e/f/9uz9wzzu+q3TkqV/xC58VvOvbTv7+1736a+56werPBHeVt572
98947J0f/cufel392ZM/M/qMv/jQY/1/fft/ffsPv+cd/3L6R1/3NT/y+ie/6MQz/uE1P3jf1z7w
j3/7aPDOZ/3owtLxd7/8N/7sx77/1T/9Q2/+xZ0v/Ntv/qE/fevRz/rte8dag49Vnv/9r/jBX/7r
C2v/8y1/9rPPedX9P/3yT7z97gf/+rd2Xnnks/4h/6GP/e4r3F/8n3f/1m+P/f47//FNpY+d/8i/
vv7h73rV22oX3/+0L/7wP/3G/b83+NPfevGbXvOmh//HzNM+eXRw6Ls7Lzt+//f+zuV3fbh613/7
8NSXjZ9+94W3fPkvL1341wNP/4bn+1/1zAcf/qdfqJ766+//rbfuvOfJj/zcz/2vDx3/wKU3fOn1
1g885duu/cWVU099z9ozvvah7334g/+rPP/jj/3WXSvP8XJf9pPf/oeDo6/6lo//zOqXvPLwzzQe
2dp69S8U1j/rgfcsv/SlX/L9b/jTzd96Ru7i2dVXvOi9a2/5hh8/96+ffPmzbxRe9d5/+PlDv/GC
573r137t87/5Z8fqf/7Tv/6a+sI/uMt/+aqPv/2Fn/ib+q/+zd8vfNtT77/3rs970l1P+umycO4W
0iwKyZ+Wh8/n8CEUgwjIHrxV7nv5k5fv/vwnfc5d933hPXefeeRHf7J41fquNz31P75t8asPvMZ/
7c73fuaTEb6e/OzP+Mzc3V/6k3d95lNyn/PZT/6sL8jnPucpT777C5/8GU968pc+6clf9BV35XOf
q6pc+/ynf+ILvumTzV71y779PR/84OmPPe3u5x79hn//nDd9w5e99Wc/+p6/mnzTw/f+vH1w5/e+
q/v2Bz7z/h/8rA886w3/5c8e+M8v/sMved6vvq/6GTcOF99xdfs/vPyhY8d+/C3VUx9wH33gS77z
9cc/d/v9hz9c2PqjP/2mj5y79/Xf0TzxtZerP/aVc5Wzd7/ty//ug2/7mg8cLFY3v/jM4c3Nd3mv
6V+99/Qn1l7w26Wvedlffezo4qmvetVPnMs/dPcLXv6Bhx58c678jje+7L6f/aWfeuPd7is6L1l7
5I9fWfrM5vY3NH7+c9/9ruNv+dYv+sq3/vNHXv6132d/0dPWvvPp57/wH1//t+/+m+6zXv6CQ3/z
FOvsh//k2Z/1t1//jeHi4nv/vjn10VN/+ZZ3/u7HVj802r/02nd88lf7Xu2r3vD5b/qxP7Be+T/e
/a6/+IPPe2n146f++t5rb7zwgz9V/KYvvacUOr909dnP+39/9dELr/mu3AeXf+CpX//r9zznF37n
8774a4uvffSFi3/0G//j0fY3v/EpK/eX3zb5oPdZF9/5pZ94YeWlB1/SrF344OVDz/yHv7j2il8/
/UVf53/kP6098s1/+KMv/LU3vPunPvH8xuu+4v0/8NQH/uaPluvnT/3lox+79Adv+bv3vObzXvbM
ua03Xv6A/Yr3H3r7n58sve/F//nd7/uC//nLd/+75+Q+ef2vvsUeed3bn/nZbxl99Ft++9yBr3zD
ox/4wzdeePGXfPfZd/35bzztD7+8/OEXP+vzvvvb3jz73u5vTLmf95Xva//lha9+0sOfMfbBT/zT
9Mb19za//bnf+plf/bR7zh7/1tfnXvk9/8/Vt//MA3/6T9/z8G++7H3HXv7kCQKr5wJYvefoe6pH
P/rq5n3LLz77vqd8+zf+zgcXThFYbSHUqCfP/cXPves7XveO3/vOf/6JL2s++de+4iN/9KHJ93/9
2qt/Z+rrP/6kN979tgfe/61P+eSH/9+3Pv/31xp3/cp9L/jJM4dWn/Tjz/7X1/3Tudd/yx/+8E88
+dxZf27hOR95Y+tXpr/79/7b71af+jndD31jeOLpP/aq8yNrP/zd76zd2/rOl7Te9cpn/8GbKs8d
ef35t/zym+/7+W/4oc+e/fPf7U/cKD/zQ095xUef95HRL/3NT9w99zv3/Obnfctf9X/96f/0j2/7
0rn3vM/+mx/+6Zf+y598+FcK/98X/9nvPTq48pJve+vfVp7xwxt/8QuvXTj6DX/3sjcsv/tvXvbv
fm3xpZ/zpl//4Mv++Pw3Pu19y8975413PtweOf+U0X+9sPy/Xv3x7/vId33nw2/bmfyJPx+x/7Hz
yauvffQF79/8om/ayf/Es/772q+vLP6nlY+8+eNf/ozJd7yidu757/2pr3pm/fRHf+HfHX3Gr3zl
XZ73sz/yG1/5e2ev/shb/+Wjv//xjf/yhd/xyPGZtx360ac8e6Lz2t889Kzi83574sv+6LP/7l8/
46de/4E/e9vf/tIr7c/+y5GpH5956YXrX/7ekZe99qVv/4dvm/4lb+q+2fJ7P/BzwU+3Bu8f++vC
Q1/7Ba977drTf2T5wR88UfndHz/1de/4gkee8XdHP/G0H/qSw6947WsW3/ne73jVxz/z9X/0jKt3
z7/k46+7621P+uMX/Ievf9l/eH/n3f/868/8J+f7/+op/ndsfN+TWne/afmN3/uJr/n6H3rw49/8
1Jd/9ZvCFxfnfubur/vGT373v//VQ7977VXP+pI/ud5683Of9sUfa/7+q3/28gv/4Vdf7rzpjc+Z
++jXv+4/P/CWV1/+/Je8eOHh+U/3dfpv7rMX/eewKUP4ePrY0/97Ikn/HT06XrlD/z0RnwNxxVNk
FCbqp8qEwRVaRfTUsc5QfmLJe1MiJzcKo2XXt7EwG2pS+H0oJtHNkW+wmr2ga/sdh7zMw0k0k85f
WpyFb8gCAgeoeMIYhTGmB+B74ZhQIpNj0bgnx+pe3x3jEdcqE2P5JbS/gGYd+MpDO7M9aSYbEm4m
3IPT+TfI0N3kJ/v8izZOIuB1g5bf2L71PvY6/4ABkuf/ePnYnfP/RHyOOxP/5wP5nc+dz53Pnc+d
z53Pnc+dz53Pnc+dz53Pnc+dz53Pnc+dz53P/6Wf/x9FxpyEAIACAA==
