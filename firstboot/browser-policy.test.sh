#!/bin/sh
set -e
root="$(dirname "$0")/.."
j="$root/branding/image/browser-policies/cyberdeck-local-http.json"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d=={"HttpAllowlist":["127.0.0.1","localhost","[::1]"]}' "$j"
for d in etc/opt/chrome etc/brave etc/chromium; do grep -q "$d" "$root/build/amd64/auto/config"; done
echo "PASS browser policy"

# Version 1: Google Chrome is the default browser, Brave stays installed as the fallback.
fail=0
bad() { echo "FAIL default browser: $*"; fail=1; }
ok() { echo "ok   default browser: $*"; }
mime=${root}/branding/image/mimeapps.list
for k in text/html application/xhtml+xml x-scheme-handler/http x-scheme-handler/https; do
	if grep -qxF "${k}=google-chrome.desktop;brave-browser.desktop" "${mime}"; then
		ok "mimeapps ${k} = Chrome, then Brave"
	else
		bad "mimeapps ${k} is not 'google-chrome.desktop;brave-browser.desktop'"
	fi
done
grep -qxF 'BrowserApplication=google-chrome.desktop' "${root}/branding/image/kdeglobals" \
	&& ok "kdeglobals BrowserApplication=google-chrome.desktop" || bad "kdeglobals BrowserApplication is not Chrome"
grep -q 'install -m 0644 "\$B/mimeapps.list" /etc/xdg/mimeapps.list' "${root}/installer/cyberdeck-apply-image" \
	&& grep -q 'install -m 0644 "\$B/mimeapps.list" /etc/skel/.config/mimeapps.list' "${root}/installer/cyberdeck-apply-image" \
	&& ok "mimeapps.list is installed to /etc/xdg and /etc/skel/.config" || bad "mimeapps.list is not installed to /etc/xdg and skel"
grep -q 'install -m 0644 "\$B/kdeglobals" /etc/xdg/kdeglobals' "${root}/installer/cyberdeck-apply-image" \
	&& ok "kdeglobals is installed to /etc/xdg" || bad "kdeglobals is not installed to /etc/xdg"

# update-alternatives: Brave at 150 (below Chrome's own 200), Chrome at 300, automatic mode,
# and nothing forces Brave with --set.
AI=${root}/installer/cyberdeck-apply-image
CI=${root}/installer/cyberdeck-chrome-install
for alt in x-www-browser gnome-www-browser; do
	grep -q -- "--install /usr/bin/${alt} ${alt} /usr/bin/brave-browser 150" "${AI}" \
		&& ok "image build registers Brave for ${alt} at 150" || bad "image build does not register Brave for ${alt} at 150"
done
grep -q 'google-chrome-stable 300' "${AI}" && ok "image build registers Chrome at 300 if present" || bad "image build does not register Chrome at 300"
grep -q 'update-alternatives --auto "${alt}"' "${AI}" && ok "image build uses automatic mode" || bad "image build does not use --auto"
grep -q -- '--set x-www-browser /usr/bin/brave-browser' "${AI}" && bad "image build still forces Brave with --set" || ok "image build does not force Brave with --set"
grep -q -- '--set x-www-browser' "${CI}" && bad "Chrome installer still forces a browser with --set" || ok "Chrome installer does not force a browser with --set"
grep -q 'for alt in x-www-browser gnome-www-browser' "${CI}" && grep -q 'google-chrome-stable 300' "${CI}" \
	&& ok "Chrome installer registers Chrome at 300 for both www-browser alternatives" || bad "Chrome installer does not register Chrome at 300 for both alternatives"
# the alternatives step must be in the part that runs for every profile
python3 - "${AI}" <<'PY' || fail=1
import re, sys
stack = []; where = None
for i, l in enumerate(open(sys.argv[1]), 1):
    s = l.strip()
    if s.startswith('#'):
        continue
    if re.match(r'^if\b', s):
        stack.append(s)
    elif re.match(r'^else\b', s) and stack:
        stack[-1] = 'ELSE-of ' + stack[-1]
    elif re.match(r'^fi\b', s) and stack:
        stack.pop()
    if 'update-alternatives --install /usr/bin/x-www-browser x-www-browser /usr/bin/brave-browser 150' in s:
        where = list(stack)
if where is None:
    print("FAIL default browser: Brave alternatives line not found"); sys.exit(1)
if any('profile' in w for w in where):
    print("FAIL default browser: alternatives step is inside a profile branch:", where); sys.exit(1)
print("ok   default browser: alternatives step runs for every profile (Full and Lite)")
PY
# Brave is still installed in both profiles and stays in the menu.
grep -q 'apt-get install -y --no-install-recommends brave-browser' "${root}/build/amd64/config/hooks/normal/0500-cyberdeck-image.hook.chroot" \
	&& ok "Lite installs Brave in the image" || bad "Lite no longer installs Brave"
grep -q 'apt-get install -y brave-browser' "${AI}" && ok "Full installs Brave in the image" || bad "Full no longer installs Brave"
# shortcuts that open web pages already prefer Chrome
grep -q 'for b in google-chrome-stable google-chrome brave-browser' "${root}/firstboot/cyberdeck-open-web" \
	&& ok "cyberdeck-open-web tries Chrome first, then Brave" || bad "cyberdeck-open-web order changed"
# Behaviour of the Chrome installer's mimeapps rewrite: old Brave-only defaults become
# Chrome-then-Brave; the new defaults and any other choice stay as they are.
t=$(mktemp -d)
sed_line=$(grep -o "sed -i -E 's#[^']*#'" "${CI}" | head -1)
if [ -n "${sed_line}" ]; then
	printf 'text/html=brave-browser.desktop\napplication/xhtml+xml=brave-browser.desktop\nx-scheme-handler/http=brave-browser.desktop\nx-scheme-handler/https=brave-browser.desktop\n' > "${t}/old"
	printf 'x-scheme-handler/https=firefox-esr.desktop\n' > "${t}/other"
	cp "${mime}" "${t}/new"
	for f in old other new; do eval "${sed_line} \"\${t}/${f}\""; done
	[ "$(grep -c '=google-chrome.desktop;brave-browser.desktop$' "${t}/old")" = 4 ] && ok "Chrome installer rewrites the 4 old Brave-only defaults" || bad "Chrome installer rewrite of old Brave-only defaults"
	grep -qxF 'x-scheme-handler/https=firefox-esr.desktop' "${t}/other" && ok "Chrome installer leaves another browser choice alone" || bad "Chrome installer changed another browser choice"
	cmp -s "${mime}" "${t}/new" && ok "Chrome installer leaves the new defaults unchanged" || bad "Chrome installer changed the new defaults"
else
	bad "Chrome installer mimeapps sed line not found"
fi
rm -rf "${t}"
# update-alternatives behaviour (temp dirs, no root): Brave 150 alone -> Brave; Chrome's own
# postinst 200 -> Chrome; Chrome 300 -> Chrome; user manual Brave is kept by --install but not
# by --auto. Safe here: the Chrome timer service only runs while Chrome is missing, so
# cyberdeck-chrome-install does not rerun once Chrome is installed.
if command -v update-alternatives >/dev/null 2>&1; then
	t=$(mktemp -d); mkdir -p "${t}/adm" "${t}/alt" "${t}/bin"; touch "${t}/bin/brave" "${t}/bin/chrome"
	ua() { update-alternatives --altdir "${t}/alt" --admindir "${t}/adm" "$@" >/dev/null 2>&1 || true; }
	cur() { basename "$(readlink -f "${t}/bin/x-www-browser")"; }
	ua --install "${t}/bin/x-www-browser" x-www-browser "${t}/bin/brave" 150; ua --auto x-www-browser
	[ "$(cur)" = brave ] && ok "alternatives: Brave only -> Brave" || bad "alternatives: Brave only gave $(cur)"
	ua --install "${t}/bin/x-www-browser" x-www-browser "${t}/bin/chrome" 200
	[ "$(cur)" = chrome ] && ok "alternatives: Chrome postinst (200) -> Chrome" || bad "alternatives: Chrome 200 gave $(cur)"
	ua --install "${t}/bin/x-www-browser" x-www-browser "${t}/bin/chrome" 300; ua --auto x-www-browser
	[ "$(cur)" = chrome ] && ok "alternatives: Chrome 300 -> Chrome" || bad "alternatives: Chrome 300 gave $(cur)"
	# Chrome's prerm removes its alternative when the package is removed
	ua --remove x-www-browser "${t}/bin/chrome"
	[ "$(cur)" = brave ] && ok "alternatives: Chrome removed -> Brave again" || bad "alternatives: Chrome removed gave $(cur)"
	rm -rf "${t}"
fi
if [ "${fail}" = 0 ]; then echo "PASS default browser"; else echo "FAIL default browser"; exit 1; fi
