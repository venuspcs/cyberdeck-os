#!/bin/sh
# The shipped KWin shortcut file must leave Ctrl+F1-F4 unbound so apps can
# use them (Windows-style Ctrl+F4 closes a browser tab).
set -eu

root=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)

# Match a live command. A commented copy of the same text does not count.
active_install() {
	file=$1
	pattern=$2
	grep -E "$pattern" "$file" >/dev/null
}

# 0 when [kwin] unbinds Switch to Desktop 1-4 (active shortcut none or empty).
check_file() {
	file=$1
	[ -f "$file" ] || return 1
	awk '
		/^\[/ { section = ($0 == "[kwin]") }
		section && /^Switch to Desktop [1-4]=/ {
			line = $0
			split(line, kv, "=")
			key = kv[1]
			n = split(kv[2], f, ",")
			active = f[1]
			if (active == "none" || active == "") {
				ok[key] = 1
			}
		}
		END {
			for (i = 1; i <= 4; i++) {
				if (!ok["Switch to Desktop " i]) exit 1
			}
			exit 0
		}
	' "$file"
}

chroot_install='^cp "\$\{ROOT\}/branding/image/kglobalshortcutsrc" config/includes.chroot_after_packages/etc/xdg/kglobalshortcutsrc$'
apply_xdg='^[[:space:]]*install -m 0644 "\$B/kglobalshortcutsrc" /etc/xdg/kglobalshortcutsrc$'
apply_skel='^[[:space:]]*install -m 0644 "\$B/kglobalshortcutsrc" /etc/skel/\.config/kglobalshortcutsrc$'

if [ "${1:-}" = "--self-test" ]; then
	tmp=$(mktemp -d)
	trap 'rm -rf "$tmp"' EXIT
	printf '%s\n' '[kwin]' \
		'Switch to Desktop 1=none,none,Switch to Desktop 1' \
		'Switch to Desktop 2=none,none,Switch to Desktop 2' \
		'Switch to Desktop 3=none,none,Switch to Desktop 3' \
		'Switch to Desktop 4=none,none,Switch to Desktop 4' > "${tmp}/ok"
	check_file "${tmp}/ok"
	printf '%s\n' '[kwin]' \
		'Switch to Desktop 1=Ctrl+F1,Ctrl+F1,Switch to Desktop 1' \
		'Switch to Desktop 2=none,none,Switch to Desktop 2' \
		'Switch to Desktop 3=none,none,Switch to Desktop 3' \
		'Switch to Desktop 4=none,none,Switch to Desktop 4' > "${tmp}/bound"
	if check_file "${tmp}/bound"; then
		echo "kglobalshortcutsrc self-test accepted Ctrl+F1 still bound" >&2
		exit 1
	fi
	printf '%s\n' '[kwin]' 'Switch to Desktop 1=none,none,Switch to Desktop 1' > "${tmp}/partial"
	if check_file "${tmp}/partial"; then
		echo "kglobalshortcutsrc self-test accepted a file missing desktops 2-4" >&2
		exit 1
	fi
	printf '%s\n' '[plasmashell]' 'foo=none,none,foo' > "${tmp}/wrongsection"
	if check_file "${tmp}/wrongsection"; then
		echo "kglobalshortcutsrc self-test accepted unbindings outside [kwin]" >&2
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
if ! check_file "${shipped}"; then
	echo "kglobalshortcutsrc: ${shipped} does not unbind Ctrl+F1-F4 in [kwin]" >&2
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
echo "PASS kglobalshortcutsrc frees Ctrl+F1-F4"
