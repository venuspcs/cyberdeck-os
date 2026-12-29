#!/usr/bin/env python3
"""Cyberdeck OS 2.0.2 update: Flatpak Chrome fixes and version bump to 2.0.2.

Run by the cyberdeck-archive-keyring postinst (and by the 2.0.2 image builds).
Idempotent. Works on Cyberdeck OS 2.0, 2.0.1 (Pi 5 v5) and the 2.0 WSL2 image.
Scripts are patched in place, so edition-specific or 2.0.1 content is kept.
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD_ID = "2.0.2-20261229"
MARK = "2.0.2:"


def log(msg):
    print("cyberdeck-202-update: " + msg)


def read(p):
    with open(p, encoding="utf-8", errors="surrogateescape") as fh:
        return fh.read()


def atomic_write(path, text, mode=None):
    parent = os.path.dirname(path) or "."
    st = os.stat(path) if os.path.exists(path) else None
    fd, tmp = tempfile.mkstemp(prefix=".cd202-", dir=parent)
    with os.fdopen(fd, "wb") as fh:
        fh.write(text.encode("utf-8", errors="surrogateescape"))
    os.chmod(tmp, mode if mode is not None else ((st.st_mode & 0o777) if st else 0o644))
    if st is not None and os.geteuid() == 0:
        os.chown(tmp, st.st_uid, st.st_gid)
    os.replace(tmp, path)


def install_file(src, dst, mode):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst) and read(dst) == read(src):
        os.chmod(dst, mode)
        return
    atomic_write(dst, read(src), mode)
    log("installed " + dst)


def patch(path, fn):
    if not os.path.isfile(path) or os.path.islink(path):
        return False
    old = read(path)
    new = fn(old)
    if new != old:
        atomic_write(path, new)
        log("patched " + path)
        return True
    return False


def between(fixed_path, start, end):
    fixed = read(fixed_path)
    s = fixed.index(start)
    e = fixed.index(end, s)
    return fixed[s:e]


def patch_chrome_install(t):
    if MARK in t:
        return t
    anchor = "if [ ! -x /usr/bin/google-chrome-stable ]; then\n"
    if anchor not in t or "set -u\n" not in t:
        log("cyberdeck-chrome-install: unexpected content, left unchanged")
        return t
    funcs = between(os.path.join(HERE, "cyberdeck-chrome-install"), "FP_HELPER=", 'if flatpak_chrome; then')
    t = t.replace("set -u\n", "set -u\n# 2.0.2: Flatpak Google Chrome (com.google.Chrome) counts as installed, so the native\n# package is not installed next to it, and a browser the user picked is never replaced.\n" + funcs, 1)
    t = t.replace(anchor, 'if flatpak_chrome; then\n\techo "cyberdeck-chrome-install: Flatpak Google Chrome (com.google.Chrome) is installed; not installing the native package" >&2\n\t"${FP_HELPER}" --apply || true\nelif [ ! -x /usr/bin/google-chrome-stable ]; then\n', 1)
    tail_start = "for apps in /etc/xdg/mimeapps.list /etc/skel/.config/mimeapps.list; do\n"
    i = t.find(tail_start)
    j = t.rfind("exit 0")
    if i != -1 and j > i:
        body = t[i:j]
        indented = "".join(("\t" + ln if ln.strip() else ln) for ln in body.splitlines(True))
        t = t[:i] + 'if user_chose_browser; then\n\techo "cyberdeck-chrome-install: a user picked a different default browser; leaving browser defaults alone" >&2\nelse\n' + indented + "fi\n" + t[j:]
    return t


def patch_theme(t):
    if "def flatpak_chrome_installed():" in t:
        return t
    s = t.find("def apply_lock_and_browser(wall):")
    e = t.find("def once():")
    if s == -1 or e == -1 or e < s:
        log("cyberdeck-theme: unexpected content, left unchanged")
        return t
    return t[:s] + between(os.path.join(HERE, "cyberdeck-theme"), "def flatpak_chrome_installed():", "def once():") + t[e:]


RECIPE_ADD = """\t# 2.0.2: Flatpak Google Chrome (com.google.Chrome) counts as Chrome being installed.
\tif [ -x /usr/lib/cyberdeck/cyberdeck-chrome-flatpak ] && /usr/lib/cyberdeck/cyberdeck-chrome-flatpak --installed; then
\t\tif recipe_dry; then printf 'SKIP Google Chrome is already installed as Flatpak com.google.Chrome\\n'; return 0; fi
\t\t/usr/lib/cyberdeck/cyberdeck-chrome-flatpak --apply || true
\t\treturn 0
\tfi
"""


def patch_recipes(t):
    if MARK in t:
        return t
    a = "recipe_google_chrome() {\n"
    if a in t:
        t = t.replace(a, a + RECIPE_ADD, 1)
    old = '\t\tgoogle-chrome) [ -x /usr/bin/google-chrome-stable ] || { [ "$(dpkg --print-architecture 2>/dev/null)" = "arm64" ] && command -v chromium >/dev/null 2>&1; } ;;'
    new = '\t\tgoogle-chrome) [ -x /usr/bin/google-chrome-stable ] || { [ -x /usr/lib/cyberdeck/cyberdeck-chrome-flatpak ] && /usr/lib/cyberdeck/cyberdeck-chrome-flatpak --installed; } || { [ "$(dpkg --print-architecture 2>/dev/null)" = "arm64" ] && command -v chromium >/dev/null 2>&1; } ;;'
    return t.replace(old, new, 1)


def patch_open_web(t):
    if MARK in t:
        return t
    old = 'for b in google-chrome-stable google-chrome brave-browser; do\n'
    if old not in t:
        return t
    t = t.replace(old, 'for b in google-chrome-stable google-chrome; do\n', 1)
    add = '# 2.0.2: Flatpak Google Chrome counts as the installed Chrome.\nif command -v flatpak >/dev/null 2>&1 && { flatpak info --system com.google.Chrome >/dev/null 2>&1 || flatpak info --user com.google.Chrome >/dev/null 2>&1; }; then\n\texec flatpak run com.google.Chrome "${url}"\nfi\nif command -v brave-browser >/dev/null 2>&1; then\n\texec brave-browser "${url}"\nfi\nexec xdg-open "${url}"\n'
    k = t.rfind('exec xdg-open "${url}"')
    return t[:k] + add


def patch_world_monitor(t):
    if MARK in t:
        return t
    old = 'for b in google-chrome google-chrome-stable chromium chromium-browser brave-browser; do\n'
    if old not in t:
        return t
    new = 'for b in google-chrome google-chrome-stable; do\n  command -v "$b" >/dev/null 2>&1 && exec "$b" --app="$URL" --class=WorldMonitor\ndone\n# 2.0.2: Flatpak Google Chrome counts as the installed Chrome.\nif command -v flatpak >/dev/null 2>&1 && { flatpak info --system com.google.Chrome >/dev/null 2>&1 || flatpak info --user com.google.Chrome >/dev/null 2>&1; }; then\n  exec flatpak run com.google.Chrome --app="$URL" --class=WorldMonitor\nfi\nfor b in chromium chromium-browser brave-browser; do\n'
    return t.replace(old, new, 1)


def patch_picker(t):
    if "def cyberdeck_chrome_command():" in t:
        return t
    if "APP_MAP = [\n" not in t or '("Edge", "Google Chrome", "google-chrome-stable"),' not in t:
        return t
    func = between(os.path.join(HERE, "cyberdeck-windows-picker"), "def cyberdeck_chrome_command():", "APP_MAP = [\n")
    t = t.replace("APP_MAP = [\n", func + "APP_MAP = [\n", 1)
    t = t.replace('("Edge", "Google Chrome", "google-chrome-stable"),', '("Edge", "Google Chrome", "cyberdeck-chrome"),', 1)
    t = t.replace('launch(APP_MAP[r][2])', 'launch(cyberdeck_chrome_command() if APP_MAP[r][2] == "cyberdeck-chrome" else APP_MAP[r][2])', 1)
    return t


def bump_versions(root):
    j = lambda *p: os.path.join(root, *p)
    for rel in ("usr/lib/os-release", "usr/share/cyberdeck/branding/os-release", "etc/os-release"):
        p = j(rel)
        if rel == "etc/os-release" and os.path.islink(p):
            continue
        if not os.path.isfile(p):
            continue
        t = read(p)
        if "ID=cyberdeck" not in t:
            continue
        wsl = "WSL2" in t
        if wsl:
            t = re.sub(r'^PRETTY_NAME=.*$', 'PRETTY_NAME="Cyberdeck OS 2.0.2 (WSL2)"', t, flags=re.M)
            t = re.sub(r'^VERSION=.*$', 'VERSION="2.0.2 (trixie)"', t, flags=re.M)
            t = re.sub(r'^VERSION_ID=.*$', 'VERSION_ID="2.0.2"', t, flags=re.M)
        else:
            t = re.sub(r'^PRETTY_NAME=.*$', 'PRETTY_NAME="Cyberdeck OS Version 2.0.2"', t, flags=re.M)
            t = re.sub(r'^VERSION=.*$', 'VERSION="Version 2.0.2"', t, flags=re.M)
            t = re.sub(r'^VERSION_ID=.*$', 'VERSION_ID=2.0.2', t, flags=re.M)
            t = re.sub(r'^VARIANT=.*$', 'VARIANT="Version 2.0.2"', t, flags=re.M)
            t = re.sub(r'^VARIANT_ID=.*$', 'VARIANT_ID=2.0.2', t, flags=re.M)
        if re.search(r'^BUILD_ID=', t, flags=re.M):
            t = re.sub(r'^BUILD_ID=.*$', 'BUILD_ID=' + BUILD_ID, t, flags=re.M)
        atomic_write(p, t, 0o644)
    for rel in ("etc/xdg/kcm-about-distrorc", "usr/share/cyberdeck/branding/kcm-about-distrorc"):
        patch(j(rel), lambda t: re.sub(r'^Variant=Version 2\.0(\.\d+)?$', 'Variant=Version 2.0.2', t, flags=re.M) if "Cyberdeck OS" in t else t)
    def branding_desc(t):
        t = t.replace('version: "Version 2.0"', 'version: "Version 2.0.2"').replace('version: "Version 2.0.1"', 'version: "Version 2.0.2"')
        t = re.sub(r"^(\s*shortVersion: )\"2\.0(\.1)?\"$", r'\g<1>"2.0.2"', t, flags=re.M)
        return t.replace('Cyberdeck OS Version 2.0"', 'Cyberdeck OS Version 2.0.2"')
    patch(j("etc/calamares/branding/cyberdeck/branding.desc"), branding_desc)
    def text_bump(t):
        t = re.sub(r'Version 2\.0(\.1)?(?![.\d])', 'Version 2.0.2', t)
        t = re.sub(r'Cyberdeck OS 2\.0(\.1)?(?![.\d])', 'Cyberdeck OS 2.0.2', t)
        t = re.sub(r'^DISTRIB_RELEASE=2\.0(\.1)?$', 'DISTRIB_RELEASE=2.0.2', t, flags=re.M)
        return t
    for rel in ("etc/issue", "etc/issue.net", "etc/motd", "etc/lsb-release",
                "usr/share/cyberdeck/branding/issue", "usr/share/cyberdeck/branding/issue.net",
                "usr/share/cyberdeck/branding/motd", "usr/share/cyberdeck/branding/lsb-release",
                "usr/share/cyberdeck/branding/plasma-welcomerc", "usr/local/bin/cyberdeck-info"):
        patch(j(rel), text_bump)
    patch(j("usr/lib/cyberdeck/cyberdeck_app.py"), lambda t: re.sub(r'return os_release\(\)\.get\("VERSION_ID", "2\.0(\.1)?"\)', 'return os_release().get("VERSION_ID", "2.0.2")', t))
    patch(j("usr/bin/cyberdeck-welcome-center"), lambda t: t.replace("Read the complete Cyberdeck OS 2.0.1 guide.", "Read the complete Cyberdeck OS 2.0.2 guide.").replace("Read the complete Cyberdeck OS 2.0 guide.", "Read the complete Cyberdeck OS 2.0.2 guide."))


AIME_MARK = "2.0.2: AIME releases"
AIME_URL_NEW = "https://github.com/venuspcs/aime/releases/latest"
AIME_URL_OLD = "https://github.com/venuspcs/cyberdeck-os/releases?q=aime"

PICKER_PY = "import json, os, platform, re, sys\ntext = sys.stdin.read()\ndec = json.JSONDecoder()\nrels, i = [], 0\nwhile i < len(text):\n    while i < len(text) and text[i].isspace():\n        i += 1\n    if i >= len(text):\n        break\n    try:\n        page, i = dec.raw_decode(text, i)\n    except ValueError:\n        break\n    rels.extend(page if isinstance(page, list) else [])\n# 2.0.2: AIME releases live on venuspcs/aime with v* tags (v3.3.0); the older\n# venuspcs/cyberdeck-os releases used aime-v* tags. Both are accepted.\nTAG_RE = re.compile(r\"^(?:aime-)?v(\\d+(?:\\.\\d+)*)$\")\nm = os.environ.get(\"CYBERDECK_AIME_ARCH\") or platform.machine()\nARCH = {\"x86_64\": \"x86_64\", \"amd64\": \"x86_64\", \"aarch64\": \"aarch64\", \"arm64\": \"aarch64\"}.get(m, m)\nARCHES = (\"x86_64\", \"aarch64\", \"amd64\", \"arm64\")\ndef ok(r):\n    return bool(TAG_RE.match(str(r.get(\"tag_name\", \"\")))) and not r.get(\"draft\") and not r.get(\"prerelease\")\ndef assets(r):\n    fps = [a for a in r.get(\"assets\", []) if a.get(\"name\", \"\").endswith(\".flatpak\")]\n    pick = next((a for a in fps if ARCH in a[\"name\"]), None)\n    if pick is None:\n        # A bundle that names no architecture is taken as is; a bundle for the other\n        # architecture is never installed.\n        pick = next((a for a in fps if not any(x in a[\"name\"] for x in ARCHES)), None)\n    sums = next((a for a in r.get(\"assets\", []) if a.get(\"name\") == \"SHA256SUMS\"), None)\n    if sums is None:\n        sums = next((a for a in r.get(\"assets\", []) if a.get(\"name\") == \"SHA256SUMS.txt\"), None)\n    return (pick or {}).get(\"browser_download_url\", \"\"), (sums or {}).get(\"browser_download_url\", \"\")\ndef key(r):\n    return tuple(int(n) for n in TAG_RE.match(r[\"tag_name\"]).group(1).split(\".\"))\ncand = [r for r in rels if ok(r) and all(assets(r))]\nif not cand:\n    sys.exit(1)\nr = max(cand, key=key)\nfp, sums = assets(r)\nprint(r[\"tag_name\"], fp, sums)"

CATALOG_PICKER_PY = "import json, os, platform, re, sys\ntext = sys.stdin.read()\ndec = json.JSONDecoder()\nrels, i = [], 0\nwhile i < len(text):\n    while i < len(text) and text[i].isspace():\n        i += 1\n    if i >= len(text):\n        break\n    try:\n        page, i = dec.raw_decode(text, i)\n    except ValueError:\n        break\n    rels.extend(page if isinstance(page, list) else [])\n# 2.0.2: venuspcs/aime uses v* tags (v3.3.0); older aime-v* tags are accepted too.\nTAG_RE = re.compile(r\"^(?:aime-)?v(\\d+(?:\\.\\d+)*)$\")\nm = os.environ.get(\"CYBERDECK_AIME_ARCH\") or platform.machine()\nARCH = {\"x86_64\": \"x86_64\", \"amd64\": \"x86_64\", \"aarch64\": \"aarch64\", \"arm64\": \"aarch64\"}.get(m, m)\nARCHES = (\"x86_64\", \"aarch64\", \"amd64\", \"arm64\")\ndef assets(r):\n    fps = [a.get(\"name\", \"\") for a in r.get(\"assets\", []) if a.get(\"name\", \"\").endswith(\".flatpak\")]\n    fp = any(ARCH in n for n in fps) or any(not any(x in n for x in ARCHES) for n in fps)\n    sums = any(a.get(\"name\") in (\"SHA256SUMS\", \"SHA256SUMS.txt\") for a in r.get(\"assets\", []))\n    return fp and sums\ndef ok(r):\n    return bool(TAG_RE.match(str(r.get(\"tag_name\", \"\")))) and not r.get(\"draft\") and not r.get(\"prerelease\") and assets(r)\ncand = [r for r in rels if ok(r)]\nif cand:\n    print(max(cand, key=lambda r: tuple(int(n) for n in TAG_RE.match(r[\"tag_name\"]).group(1).split(\".\")))[\"tag_name\"])"


def patch_extras_install(t):
    if AIME_MARK in t:
        return t
    if "AIME_REPO:-venuspcs/cyberdeck-os" not in t or "aime_pick_release() {" not in t:
        log("cyberdeck-extras-install: no AIME release picker, left unchanged")
        return t
    t = t.replace('AIME_REPO="' + "$" + '{AIME_REPO:-venuspcs/cyberdeck-os}"', 'AIME_REPO="' + "$" + '{AIME_REPO:-venuspcs/aime}"  # 2.0.2: AIME releases moved to venuspcs/aime (v* tags)', 1)
    s = t.index("aime_pick_release() {\n")
    e = t.index("\n}\n", s) + len("\n}\n")
    t = t[:s] + "aime_pick_release() {\n\tpython3 -c '\n" + PICKER_PY + "\n'\n}\n" + t[e:]
    t = t.replace("(newest non-draft, non-prerelease aime-v*)", "(newest non-draft, non-prerelease release; v* or aime-v* tag)")
    t = t.replace("No published AIME release (aime-v*)", "No published AIME release")
    t = t.replace("grep -q 'api.github.com/repos/venuspcs/cyberdeck-os/releases'", "grep -q 'api.github.com/repos/venuspcs/aime/releases'")
    return t


def patch_catalog(t):
    if AIME_MARK in t:
        return t
    if "cyberdeck_aime_latest_tag() {" not in t:
        return t
    t = t.replace("$" + "{AIME_REPO:-venuspcs/cyberdeck-os}", "$" + "{AIME_REPO:-venuspcs/aime}", 1)
    head = "\t_aime_latest_cache=$" + "(printf '%s' \"$" + "{_json}\" | python3 -c '\n"
    s = t.index(head)
    body_start = s + len(head)
    e = t.index("\n' 2>/dev/null) || _aime_latest_cache=\"\"", body_start)
    t = t[:body_start] + CATALOG_PICKER_PY + t[e:]
    # inst_norm: normalise the installed version too (a recorded tag may be v3.3.0 or aime-v3.0.0)
    t = t.replace("\t_inst=$" + "(cyberdeck_aime_installed_version)\n", "\t_inst=$" + "(cyberdeck_aime_installed_version)\n\t_inst=$" + "{_inst#aime-v}; _inst=$" + "{_inst#v}\n", 1)
    t = t.replace("_rec=$" + "{_rec#aime-v}\n", "_rec=$" + "{_rec#aime-v}; _rec=$" + "{_rec#v}\n")
    t = t.replace("_inst=$" + "{_inst#aime-v}\n", "_inst=$" + "{_inst#aime-v}; _inst=$" + "{_inst#v}\n")
    t = t.replace("_latest=$" + "{_latest#aime-v}\n", "_latest=$" + "{_latest#aime-v}; _latest=$" + "{_latest#v}  # 2.0.2: AIME releases on venuspcs/aime use v* tags\n")
    return t


def fix_aime_addresses(root):
    j = lambda *p: os.path.join(root, *p)
    patch(j("usr/sbin/cyberdeck-extras-install"), patch_extras_install)
    patch(j("usr/lib/cyberdeck/cyberdeck-catalog.sh"), patch_catalog)
    u = j("usr/share/cyberdeck/aime-url")
    if os.path.isfile(u) and not os.path.islink(u):
        if read(u).strip() != AIME_URL_NEW:
            atomic_write(u, AIME_URL_NEW + "\n", 0o644)
            log("patched " + u)
    # Any other text file that still opens the old AIME releases list.
    for base in ("usr/bin", "usr/sbin", "usr/lib/cyberdeck", "usr/share/cyberdeck", "usr/share/applications", "usr/share/doc/cyberdeck-os", "etc/skel", "etc/xdg"):
        b = j(base)
        if not os.path.isdir(b):
            continue
        for dp, dns, fns in os.walk(b):
            for fn in fns:
                p = os.path.join(dp, fn)
                if os.path.islink(p) or p == u:
                    continue
                # 2.0.2: never rewrite the update folder itself (it holds the old address as a constant).
                if os.path.realpath(p).startswith(os.path.realpath(HERE) + os.sep) or "/usr/lib/cyberdeck/updates-202/" in os.path.realpath(p):
                    continue
                try:
                    if os.path.getsize(p) > 4 * 1024 * 1024:
                        continue
                    with open(p, "rb") as fh:
                        raw = fh.read()
                except OSError:
                    continue
                if AIME_URL_OLD.encode() not in raw or b"\0" in raw:
                    continue
                atomic_write(p, raw.decode("utf-8", errors="surrogateescape").replace(AIME_URL_OLD, AIME_URL_NEW))
                log("patched " + p)



# ---- 2.0.2 (Dec 23): stale user-visible versions, boot splash, docker LAN firewall, extras apt lock ----
OLDV = r"(?:1\.0|2\.0|2\.0\.1)"
ENDV = r"(?!\.?\d)"

def stale_bump(t):
    t = re.sub(r"Cyberdeck OS Version " + OLDV + ENDV, "Cyberdeck OS Version 2.0.2", t)
    t = re.sub(r"Cyberdeck OS " + OLDV + ENDV, "Cyberdeck OS 2.0.2", t)
    t = re.sub(r"\(Version " + OLDV + r"\)", "(Version 2.0.2)", t)
    t = re.sub(r'(text = ")Version ' + OLDV + '"', r'\g<1>Version 2.0.2"', t)
    t = re.sub(r"\bVersion " + OLDV + r"(?= ships with)", "Version 2.0.2", t)
    t = re.sub(r"grep -q 'Version " + OLDV + r"'", "grep -q 'Version 2.0.2'", t)
    t = re.sub(r"^DISTRIB_RELEASE=" + OLDV + r"$", "DISTRIB_RELEASE=2.0.2", t, flags=re.M)
    return t

STALE_FILES = (
    "usr/share/plymouth/themes/cyberdeck/cyberdeck.script", "usr/share/plymouth/themes/cyberdeck/cyberdeck.plymouth",
    "usr/share/cyberdeck/branding/plymouth/cyberdeck.script", "usr/share/cyberdeck/branding/plymouth/cyberdeck.plymouth",
    "usr/sbin/cyberdeck-installed-fix", "usr/lib/live/config/9990-cyberdeck-sddm",
    "etc/calamares/branding/cyberdeck/show.qml", "usr/share/cyberdeck/branding/show.qml",
    "etc/xdg/plasma-welcomerc", "usr/share/cyberdeck/branding/plasma-welcomerc",
    "etc/lsb-release.debian", "usr/share/cyberdeck/branding/lsb-release", "etc/lsb-release",
    "usr/share/applications/cyberdeck-welcome-center.desktop",
    "usr/share/grub/themes/cyberdeck/theme.txt", "usr/share/grub/themes/cyberdeck/optional/theme.txt",
    "usr/share/cyberdeck/branding/grub/theme.txt", "usr/share/cyberdeck/branding/grub/optional/theme.txt",
    "usr/share/doc/cyberdeck-os/Cyberdeck-OS-Manual.html", "usr/share/cyberdeck/branding/Cyberdeck-OS-Manual.html",
    "usr/share/cyberdeck/updates/2.0.1/manual/Cyberdeck-OS-Manual.html",
)
STALE_ODT = (
    "usr/share/doc/cyberdeck-os/Cyberdeck-OS-Manual.odt", "usr/share/cyberdeck/branding/Cyberdeck-OS-Manual.odt",
    "usr/share/cyberdeck/updates/2.0.1/manual/Cyberdeck-OS-Manual.odt",
)
STALE_PDF = (
    "usr/share/doc/cyberdeck-os/Cyberdeck-OS-Manual.pdf", "usr/share/cyberdeck/branding/Cyberdeck-OS-Manual.pdf",
    "usr/share/cyberdeck/updates/2.0.1/manual/Cyberdeck-OS-Manual.pdf",
)

def fix_odt(path):
    import zipfile, io
    if not os.path.isfile(path) or os.path.islink(path):
        return
    try:
        src = zipfile.ZipFile(path)
        items = [(i, src.read(i.filename)) for i in src.infolist()]
        src.close()
    except Exception:
        return
    out = io.BytesIO()
    mod = False
    with zipfile.ZipFile(out, "w") as z:
        for info, data in items:
            if info.filename.endswith(".xml"):
                t = data.decode("utf-8")
                n = cs_bump(stale_bump(t))
                if n != t:
                    mod = True
                data = n.encode("utf-8")
            zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
            zi.compress_type = zipfile.ZIP_STORED if info.filename == "mimetype" else zipfile.ZIP_DEFLATED
            zi.external_attr = info.external_attr
            z.writestr(zi, data)
    if mod:
        st = os.stat(path)
        tmp = path + ".cd202"
        with open(tmp, "wb") as fh:
            fh.write(out.getvalue())
        os.chmod(tmp, st.st_mode & 0o7777)
        if os.geteuid() == 0:
            os.chown(tmp, st.st_uid, st.st_gid)
        os.replace(tmp, path)
        log("patched " + path)

SPLASH_HOOK = """#!/bin/sh
# Cyberdeck OS: the boot splash shows the version from /etc/os-release (single source of truth).
set -e
PREREQ="plymouth"
prereqs() { echo "$PREREQ"; }
case "$1" in prereqs) prereqs; exit 0;; esac
V=$( . /etc/os-release 2>/dev/null; printf '%s' "\x24{VERSION_ID:-}" )
[ -n "$V" ] || exit 0
for f in "$DESTDIR"/usr/share/plymouth/themes/cyberdeck*/*.script; do
    [ -f "$f" ] || continue
    sed -i -E "s/Cyberdeck OS Version [0-9]+([.][0-9]+)*/Cyberdeck OS Version \x24{V}/g" "$f"
done
exit 0
"""

def cs_bump(t):
    # 2.0.2: the manual names the bundled CyberShield; Full and Pi 5 now ship CyberShield 1.4.1.
    t = t.replace("CyberShield 1.4.0", "CyberShield 1.5.0").replace("CyberShield 1.4.1", "CyberShield 1.5.0")
    t = t.replace("CyberNAS 1.0.0", "CyberNAS 1.1.0")
    return t.replace("AIME 3.1.0", "AIME 3.5.0").replace("AIME 3.3.0", "AIME 3.5.0")


def fix_stale_versions(root):
    j = lambda *p: os.path.join(root, *p)
    for rel in STALE_FILES:
        patch(j(rel), lambda t: cs_bump(stale_bump(t)) if "Manual.html" in rel else stale_bump(t))
    for rel in STALE_ODT:
        fix_odt(j(rel))
    pdf = os.path.join(HERE, "Cyberdeck-OS-Manual.pdf")
    if os.path.isfile(pdf):
        for rel in STALE_PDF:
            p = j(rel)
            if os.path.isfile(p) and not os.path.islink(p):
                with open(pdf, "rb") as fh:
                    new = fh.read()
                with open(p, "rb") as fh:
                    old = fh.read()
                if new != old:
                    tmp = p + ".cd202"
                    with open(tmp, "wb") as fh:
                        fh.write(new)
                    os.chmod(tmp, 0o644)
                    st = os.stat(p)
                    if os.geteuid() == 0:
                        os.chown(tmp, st.st_uid, st.st_gid)
                    os.replace(tmp, p)
                    log("updated " + p)
    hooks = j("etc/initramfs-tools/hooks")
    changed = False
    if os.path.isdir(hooks) and os.path.isdir(j("usr/share/plymouth/themes/cyberdeck")):
        hp = os.path.join(hooks, "zz-cyberdeck-splash-version")
        if not os.path.isfile(hp) or read(hp) != SPLASH_HOOK:
            atomic_write(hp, SPLASH_HOOK, 0o755)
            log("installed " + hp)
            changed = True
    return changed

def rebuild_initramfs(root):
    if root != "/" or os.geteuid() != 0:
        return
    if not os.path.exists("/usr/sbin/update-initramfs"):
        return
    if not os.path.isdir("/usr/share/plymouth/themes/cyberdeck"):
        return
    subprocess.run(["update-initramfs", "-u"], check=False)
    log("initramfs rebuilt so the boot splash shows 2.0.2")

LAN_FW_UNIT = """[Unit]
Description=Limit Nomad ports to the local network
# After the desktop is up, so dockerd is not on the path to graphical login.
After=ufw.service graphical.target

[Service]
Type=oneshot
ExecStart=/usr/sbin/cyberdeck-lan-firewall
RemainAfterExit=yes

[Install]
WantedBy=multi-user.target
"""

def fix_docker_lan_firewall(root):
    # docker.service.d/cyberdeck-firewall.conf runs /usr/sbin/cyberdeck-lan-firewall after dockerd
    # starts. When that script is missing, docker.service fails with 203/EXEC. Restore the original
    # script (it only limits Docker/ufw ports to the local network). Only act when it is missing.
    j = lambda *p: os.path.join(root, *p)
    dropdir = j("etc/systemd/system/docker.service.d")
    if not os.path.isdir(dropdir):
        return
    refs = False
    for name in sorted(os.listdir(dropdir)):
        p = os.path.join(dropdir, name)
        if name.endswith(".conf") and os.path.isfile(p) and "cyberdeck-lan-firewall" in read(p):
            refs = True
    if not refs:
        return
    script = j("usr/sbin/cyberdeck-lan-firewall")
    if os.path.exists(script):
        return
    src = os.path.join(HERE, "fw/usr/sbin/cyberdeck-lan-firewall")
    if not os.path.isfile(src):
        log("docker LAN firewall script missing from the update, left unchanged")
        return
    os.makedirs(os.path.dirname(script), exist_ok=True)
    atomic_write(script, read(src), 0o755)
    log("restored " + script + " (docker.service drop-in pointed at a missing script)")
    unit_src = os.path.join(HERE, "fw/etc/systemd/system/cyberdeck-lan-firewall.service")
    unit_text = read(unit_src) if os.path.isfile(unit_src) else LAN_FW_UNIT
    unit = j("etc/systemd/system/cyberdeck-lan-firewall.service")
    if not os.path.exists(unit):
        atomic_write(unit, unit_text, 0o644)
    wants = j("etc/systemd/system/multi-user.target.wants")
    os.makedirs(wants, exist_ok=True)
    link = os.path.join(wants, "cyberdeck-lan-firewall.service")
    if not os.path.lexists(link):
        os.symlink("/etc/systemd/system/cyberdeck-lan-firewall.service", link)
    if root == "/" and os.geteuid() == 0 and os.path.isdir("/run/systemd/system"):
        subprocess.run(["systemctl", "daemon-reload"], check=False)
        subprocess.run(["systemctl", "reset-failed", "docker.service", "docker.socket"], check=False)
        subprocess.run(["systemctl", "restart", "docker.service"], check=False)
        subprocess.run(["systemctl", "start", "cyberdeck-lan-firewall.service"], check=False)

def fix_extras_apt_lock(root):
    # Install Extras failed at first boot when another apt-get held the apt lists lock.
    # Replace the exact old snippets with the 2.0.2 versions (files stored next to this script).
    j = lambda *p: os.path.join(root, *p)
    for rel, name, mark in (("usr/lib/cyberdeck/apt-repair.sh", "apt-repair.sh", "cyberdeck_wait_apt_locks_202"),
                            ("usr/lib/cyberdeck/verbose.sh", "verbose.sh", "cyberdeck_apt_retry_202")):
        p = j(rel)
        if not os.path.isfile(p) or os.path.islink(p):
            continue
        t = read(p)
        if mark in t:
            continue
        oldf = os.path.join(HERE, "apt", name + ".old")
        newf = os.path.join(HERE, "apt", name + ".new")
        if not (os.path.isfile(oldf) and os.path.isfile(newf)):
            continue
        old, new = read(oldf), read(newf)
        if t.count(old) != 1:
            log(rel + ": unexpected content, apt lock wait left unchanged")
            continue
        atomic_write(p, t.replace(old, new, 1))
        log("patched " + p)


# ---- 2.0.2 (Dec 23): Pi 5 / ARM64 Install Extras ----
# Public Pi images have no /usr/sbin/cyberdeck-extras-install and no pkexec, so the
# Install Extras window cannot install anything. On ARM64 only, install the same
# installer, helpers and recipes as the 2.0.2 Pi image, hide apps that have no ARM64
# version, and enable trixie-backports (sdrpp, waydroid). pkexec comes in through the
# arm64 keyring package (Depends: pkexec), which makes apt install Debian's own
# signed pkexec. amd64 systems are not touched.
PI_EXTRAS_FILES = (
    ("usr/sbin/cyberdeck-extras-install", 0o755),
    ("usr/sbin/cyberdeck-ai-tools", 0o755),
    ("usr/sbin/cyberdeck-chrome-install", 0o755),
    ("usr/sbin/cyberdeck-extras", 0o755),
    ("usr/sbin/cyberdeck-home-perms", 0o755),
    ("usr/sbin/cyberdeck-menu-refresh", 0o755),
    ("usr/sbin/cyberdeck-nvidia-flatpak-gl", 0o755),
    ("usr/sbin/cyberdeck-ollama-install", 0o755),
    ("usr/sbin/cyberdeck-secureboot-sign", 0o755),
    ("usr/bin/cyberdeck-sdrplay", 0o755),
    ("usr/sbin/cyberdeck-sdrplay-setup", 0o755),
    ("usr/lib/cyberdeck/extras-recipes.sh", 0o644),
)
PI_NOARM = ("artex", "virtualbox-7.2", "steam", "lutris", "bottles", "itch", "windows-launchers",
            "wine-compat", "android-studio", "etcher", "signal", "sigdigger", "sdrconnect")
PI_NOTE = "Not available on ARM64 (Raspberry Pi)."


def root_is_arm64(root):
    for rel in ("usr/bin/dpkg", "usr/bin/bash", "usr/bin/dash", "usr/bin/uname"):
        p = os.path.join(root, rel)
        try:
            if os.path.islink(p):
                p = os.path.realpath(p)
            with open(p, "rb") as fh:
                h = fh.read(20)
        except OSError:
            continue
        if len(h) >= 20 and h[:4] == b"\x7fELF":
            return h[18] | (h[19] << 8) == 0xB7
    return False


def pi_catalog_fix(text):
    out = []
    for line in text.split("\n"):
        f = line.split("\t")
        if len(f) >= 5 and not line.startswith("#"):
            f += [""] * (12 - len(f))
            pid = f[1]
            if pid in PI_NOARM:
                f[10] = "disabled"
                if PI_NOTE not in f[8]:
                    f[8] = (PI_NOTE + " " + f[8]).strip()
                line = "\t".join(f).rstrip("\t")
            elif pid == "graphics-drivers":
                f[4] = " ".join(x for x in f[4].split() if x != "intel-media-va-driver")
                line = "\t".join(f).rstrip("\t")
            elif pid == "internet-apps":
                f[4] = " ".join(x for x in f[4].split() if x != "torbrowser-launcher")
                line = "\t".join(f).rstrip("\t")
        out.append(line)
    return "\n".join(out)


def fix_pi_extras(root):
    if not root_is_arm64(root):
        return
    j = lambda *p: os.path.join(root, *p)
    src_dir = os.path.join(HERE, "pi-extras")
    for rel, mode in PI_EXTRAS_FILES:
        src = os.path.join(src_dir, rel)
        dst = j(rel)
        if not os.path.isfile(src):
            continue
        with open(src, "rb") as fh:
            new = fh.read()
        old = None
        if os.path.isfile(dst) and not os.path.islink(dst):
            with open(dst, "rb") as fh:
                old = fh.read()
        if old == new and (os.stat(dst).st_mode & 0o7777) == mode:
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        tmp = dst + ".cd202pi"
        with open(tmp, "wb") as fh:
            fh.write(new)
        os.chmod(tmp, mode)
        if os.geteuid() == 0:
            os.chown(tmp, 0, 0)
        os.replace(tmp, dst)
        log("Pi Install Extras: installed /" + rel)
    for rel in ("usr/share/cyberdeck/extras-catalog.txt", "usr/share/cyberdeck/branding/extras-catalog.txt"):
        patch(j(rel), pi_catalog_fix)
    src = j("etc/apt/sources.list.d/debian.sources")
    if os.path.isfile(src):
        t = read(src)
        if "trixie-backports" not in t:
            t = t.rstrip("\n") + ("\n\nTypes: deb\nURIs: https://deb.debian.org/debian\n"
                                  "Suites: trixie-backports\n"
                                  "Components: main contrib non-free non-free-firmware\n"
                                  "Signed-By: /usr/share/keyrings/debian-archive-keyring.gpg\n")
            atomic_write(src, t)
            log("Pi Install Extras: enabled trixie-backports")




def install_202_ui_and_updater(root):
    """Install 2.0.2 Update Manager (with Cyberdeck Password Manager 1.0.0) and Why It's Free UI."""
    j = lambda *p: os.path.join(root, *p)
    ui_dir = os.path.join(HERE, "ui-202")
    if not os.path.isdir(ui_dir):
        return
    mapping = (
        ("usr/bin/cyberdeck-app-updater", 0o755),
        ("usr/bin/cyberdeck-control-panel", 0o755),
        ("usr/bin/cyberdeck-welcome-center", 0o755),
        ("usr/lib/cyberdeck/cyberdeck_donate.py", 0o644),
    )
    for rel, mode in mapping:
        src = os.path.join(ui_dir, rel)
        dst = j(rel)
        if os.path.isfile(src) and os.path.isdir(os.path.dirname(dst)):
            install_file(src, dst, mode)

def main():
    root = "/"
    if len(sys.argv) > 2 and sys.argv[1] == "--root":
        root = sys.argv[2]
    j = lambda *p: os.path.join(root, *p)
    osr = j("usr/lib/os-release")
    if not os.path.isfile(osr) or "ID=cyberdeck" not in read(osr):
        log("not a Cyberdeck OS system, nothing to do")
        return 0
    install_file(os.path.join(HERE, "cyberdeck-chrome-flatpak"), j("usr/lib/cyberdeck/cyberdeck-chrome-flatpak"), 0o755)
    helper = j("usr/lib/cyberdeck/cyberdeck-chrome-flatpak")
    if root != "/" and os.path.isdir(j("etc/systemd/system")):
        subprocess.run([helper, "--enable-boot-service"], check=False, env=dict(os.environ, CYBERDECK_SYSTEMD_DIR=j("etc/systemd/system")))
    patch(j("usr/sbin/cyberdeck-chrome-install"), patch_chrome_install)
    patch(j("usr/bin/cyberdeck-theme"), patch_theme)
    patch(j("usr/lib/cyberdeck/extras-recipes.sh"), patch_recipes)
    patch(j("usr/bin/cyberdeck-open-web"), patch_open_web)
    patch(j("usr/bin/cyberdeck-world-monitor"), patch_world_monitor)
    patch(j("usr/bin/cyberdeck-windows-picker"), patch_picker)
    bump_versions(root)
    fix_aime_addresses(root)
    splash_changed = fix_stale_versions(root)
    fix_docker_lan_firewall(root)
    fix_extras_apt_lock(root)
    fix_pi_extras(root)
    install_202_ui_and_updater(root)
    if splash_changed:
        rebuild_initramfs(root)
    if root == "/" and os.geteuid() == 0:
        subprocess.run([helper, "--apply"], check=False)
        subprocess.run([helper, "--enable-boot-service"], check=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
