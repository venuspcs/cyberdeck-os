#!/bin/sh
# Shipped KWin/app shortcuts must match the Windows-habit defaults:
# Ctrl+F1-F4 unbound, Ctrl+Shift+Esc Task Manager, Ctrl+Alt+Del the
# session chooser, Meta+R/Meta+S KRunner, Meta+I System Settings, and
# Spectacle region recording on Meta+Shift+R only.
set -eu

root=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)

# Match a live command. A commented copy of the same text does not count.
active_install() {
	file=$1
	pattern=$2
	grep -E "$pattern" "$file" >/dev/null
}

# Print the active-shortcut field (before the first comma) for section/key.
active_field() {
	file=$1
	section=$2
	key=$3
	awk -v section="$section" -v key="$key" '
		$0 == "[" section "]" { insec = 1; next }
		/^\[/ { insec = 0 }
		insec && index($0, key "=") == 1 {
			val = substr($0, length(key) + 2)
			split(val, f, ",")
			print f[1]
			found = 1
			exit 0
		}
		END { if (!found) exit 1 }
	' "$file"
}

# 0 when the active field is none or empty.
active_is_none() {
	field=$(active_field "$1" "$2" "$3") || return 1
	[ "$field" = "none" ] || [ "$field" = "" ]
}

# 0 when the active field has the shortcut as a \t-separated token.
active_has() {
	field=$(active_field "$1" "$2" "$3") || return 1
	printf '%s\n' "$field" | awk -v want="$4" '
		{
			n = split($0, t, /\\t/)
			for (i = 1; i <= n; i++) if (t[i] == want) exit 0
			exit 1
		}
	'
}

# 0 when [kwin] unbinds Switch to Desktop 1-4 (active shortcut none or empty).
check_desktops() {
	file=$1
	[ -f "$file" ] || return 1
	i=1
	while [ "$i" -le 4 ]; do
		active_is_none "$file" kwin "Switch to Desktop $i" || return 1
		i=$((i + 1))
	done
}

# 0 when the Windows-habit bindings in this file are present.
check_windows_habits() {
	file=$1
	check_desktops "$file" || return 1
	active_has "$file" "org.kde.plasma-systemmonitor.desktop" "_launch" "Ctrl+Shift+Esc" || return 1
	active_has "$file" "cyberdeck-session-chooser.desktop" "_launch" "Ctrl+Alt+Del" || return 1
	active_is_none "$file" "ksmserver" "Log Out" || return 1
	active_has "$file" "org.kde.krunner.desktop" "_launch" "Meta+R" || return 1
	active_has "$file" "org.kde.krunner.desktop" "_launch" "Meta+S" || return 1
	active_has "$file" "org.kde.spectacle.desktop" "RecordRegion" "Meta+Shift+R" || return 1
	if active_has "$file" "org.kde.spectacle.desktop" "RecordRegion" "Meta+R"; then
		return 1
	fi
	active_is_none "$file" "plasmashell" "stop current activity" || return 1
	active_has "$file" "systemsettings.desktop" "_launch" "Meta+I" || return 1
	# AIME talk keeps Meta+Space; this file must not take it.
	if grep -v '^#' "$file" | grep -F -q 'Meta+Space'; then
		return 1
	fi
	return 0
}

chroot_install='^cp "\$\{ROOT\}/branding/image/kglobalshortcutsrc" config/includes.chroot_after_packages/etc/xdg/kglobalshortcutsrc$'
apply_xdg='^[[:space:]]*install -m 0644 "\$B/kglobalshortcutsrc" /etc/xdg/kglobalshortcutsrc$'
apply_skel='^[[:space:]]*install -m 0644 "\$B/kglobalshortcutsrc" /etc/skel/\.config/kglobalshortcutsrc$'
chooser_bin='^install -m 0755 "\$\{ROOT\}/firstboot/cyberdeck-session-chooser" config/includes.chroot_after_packages/usr/bin/cyberdeck-session-chooser$'
chooser_app='^cp "\$\{ROOT\}/firstboot/cyberdeck-session-chooser.desktop" config/includes.chroot_after_packages/usr/share/applications/cyberdeck-session-chooser.desktop$'
chooser_accel='^cp "\$\{ROOT\}/firstboot/cyberdeck-session-chooser.desktop" config/includes.chroot_after_packages/usr/share/kglobalaccel/cyberdeck-session-chooser.desktop$'

good_file() {
	# Sample that should pass check_windows_habits.
	cat <<'SAMPLE'
[kwin]
Switch to Desktop 1=none,none,Switch to Desktop 1
Switch to Desktop 2=none,none,Switch to Desktop 2
Switch to Desktop 3=none,none,Switch to Desktop 3
Switch to Desktop 4=none,none,Switch to Desktop 4
[ksmserver]
Log Out=none,Ctrl+Alt+Del,Show Logout Screen
[cyberdeck-session-chooser.desktop]
_launch=Ctrl+Alt+Del,Ctrl+Alt+Del,Session Chooser
[org.kde.krunner.desktop]
_launch=Alt+Space\tAlt+F2\tSearch\tMeta+R\tMeta+S,Alt+Space\tAlt+F2\tSearch,KRunner
[org.kde.spectacle.desktop]
RecordRegion=Meta+Shift+R,Meta+Shift+R,Record Rectangular Region
[plasmashell]
stop current activity=none,Meta+S,Stop Current Activity
[org.kde.plasma-systemmonitor.desktop]
_launch=Ctrl+Shift+Esc\tMeta+Esc,Meta+Esc,System Monitor
[systemsettings.desktop]
_launch=Meta+I\tTools,Tools,System Settings
SAMPLE
}

if [ "${1:-}" = "--self-test" ]; then
	tmp=$(mktemp -d)
	trap 'rm -rf "$tmp"' EXIT
	good_file > "${tmp}/ok"
	check_windows_habits "${tmp}/ok"
	printf '%s\n' '[kwin]' \
		'Switch to Desktop 1=Ctrl+F1,Ctrl+F1,Switch to Desktop 1' \
		'Switch to Desktop 2=none,none,Switch to Desktop 2' \
		'Switch to Desktop 3=none,none,Switch to Desktop 3' \
		'Switch to Desktop 4=none,none,Switch to Desktop 4' > "${tmp}/bound"
	# incomplete windows-habit file must fail even if we only test desktops via check_windows_habits
	if check_desktops "${tmp}/bound"; then
		echo "kglobalshortcutsrc self-test accepted Ctrl+F1 still bound" >&2
		exit 1
	fi
	printf '%s\n' '[kwin]' 'Switch to Desktop 1=none,none,Switch to Desktop 1' > "${tmp}/partial"
	if check_desktops "${tmp}/partial"; then
		echo "kglobalshortcutsrc self-test accepted a file missing desktops 2-4" >&2
		exit 1
	fi
	printf '%s\n' '[plasmashell]' 'foo=none,none,foo' > "${tmp}/wrongsection"
	if check_desktops "${tmp}/wrongsection"; then
		echo "kglobalshortcutsrc self-test accepted unbindings outside [kwin]" >&2
		exit 1
	fi
	# Meta+R still on Spectacle recording should fail.
	good_file | sed 's/RecordRegion=Meta+Shift+R,Meta+Shift+R/RecordRegion=Meta+Shift+R\\tMeta+R,Meta+Shift+R\\tMeta+R/' > "${tmp}/spectacle"
	if check_windows_habits "${tmp}/spectacle"; then
		echo "kglobalshortcutsrc self-test accepted Meta+R still on Spectacle RecordRegion" >&2
		exit 1
	fi
	# Meta+Space taken should fail.
	good_file | sed 's/Meta+R\\tMeta+S/Meta+R\\tMeta+S\\tMeta+Space/' > "${tmp}/aime"
	if check_windows_habits "${tmp}/aime"; then
		echo "kglobalshortcutsrc self-test accepted a Meta+Space binding" >&2
		exit 1
	fi
	# Ctrl+Alt+Del still on ksmserver Log Out should fail.
	good_file | sed 's/Log Out=none,Ctrl+Alt+Del/Log Out=Ctrl+Alt+Del,Ctrl+Alt+Del/' > "${tmp}/logout"
	if check_windows_habits "${tmp}/logout"; then
		echo "kglobalshortcutsrc self-test accepted Ctrl+Alt+Del still on Log Out" >&2
		exit 1
	fi
	printf '%s\n' '# cp "${ROOT}/branding/image/kglobalshortcutsrc" config/includes.chroot_after_packages/etc/xdg/kglobalshortcutsrc' > "${tmp}/commented"
	if active_install "${tmp}/commented" "${chroot_install}"; then
		echo "kglobalshortcutsrc self-test accepted a commented install" >&2
		exit 1
	fi
	printf '%s\n' 'cp "${ROOT}/branding/image/kglobalshortcutsrc" config/includes.chroot_after_packages/etc/xdg/kglobalshortcutsrc' > "${tmp}/active"
	active_install "${tmp}/active" "${chroot_install}"
	echo "kglobalshortcutsrc self-test passed"
	exit 0
fi

shipped="${root}/branding/image/kglobalshortcutsrc"
if ! check_windows_habits "${shipped}"; then
	echo "kglobalshortcutsrc: ${shipped} is missing Windows-habit shortcuts or still binds Ctrl+F1-F4" >&2
	exit 1
fi
config="${root}/build/amd64/auto/config"
if ! active_install "${config}" "${chroot_install}"; then
	echo "kglobalshortcutsrc: auto/config does not install /etc/xdg/kglobalshortcutsrc" >&2
	exit 1
fi
if ! active_install "${root}/installer/cyberdeck-apply-image" "${apply_xdg}"; then
	echo "kglobalshortcutsrc: cyberdeck-apply-image does not install /etc/xdg/kglobalshortcutsrc" >&2
	exit 1
fi
if ! active_install "${root}/installer/cyberdeck-apply-image" "${apply_skel}"; then
	echo "kglobalshortcutsrc: cyberdeck-apply-image does not install /etc/skel/.config/kglobalshortcutsrc" >&2
	exit 1
fi
if ! active_install "${config}" "${chooser_bin}"; then
	echo "kglobalshortcutsrc: auto/config does not install cyberdeck-session-chooser to /usr/bin" >&2
	exit 1
fi
if ! active_install "${config}" "${chooser_app}"; then
	echo "kglobalshortcutsrc: auto/config does not install the session chooser desktop file" >&2
	exit 1
fi
if ! active_install "${config}" "${chooser_accel}"; then
	echo "kglobalshortcutsrc: auto/config does not install the session chooser into kglobalaccel" >&2
	exit 1
fi
if [ ! -x "${root}/firstboot/cyberdeck-session-chooser" ]; then
	echo "kglobalshortcutsrc: firstboot/cyberdeck-session-chooser is missing or not executable" >&2
	exit 1
fi
"${root}/firstboot/cyberdeck-session-chooser" --self-test
echo "PASS kglobalshortcutsrc ships Windows-habit shortcuts"
