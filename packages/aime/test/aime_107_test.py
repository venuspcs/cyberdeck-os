"""1.0.7: search query string, layout memory, local time, updates, rebuild text."""
import hashlib, json, os, sys, tempfile, time
td = tempfile.mkdtemp()
os.environ.update(
    QT_QPA_PLATFORM='offscreen', AIME_GUI_NOSINGLE='1', AIME_NO_MIGRATE='1',
    AIME_CONFIG_DIR=td + '/cfg', XDG_DATA_HOME=td + '/data', XDG_CONFIG_HOME=td + '/config',
    XDG_RUNTIME_DIR=td + '/run', HOME=td + '/home', TZ='America/Los_Angeles',
)
os.makedirs(td + '/cfg', exist_ok=True)
os.makedirs(td + '/home', exist_ok=True)
os.makedirs(td + '/run/aime', exist_ok=True)
json.dump({}, open(td + '/cfg/config.json', 'w'))
time.tzset()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'desktop'))
fails = 0

def ok(c, m):
    global fails
    print(('ok   ' if c else 'FAIL ') + m)
    fails += 0 if c else 1

from localtime import format_duration, format_local, localize_log_text
from rebuild_ref import compose_reference, read_reference_file
from updatecheck import (
    OFFLINE, auto_due, check_now, command_is_user_level, flatpak_bundle_argv, image_remote,
    is_newer, load_update_settings, newest_release, parse_sha256sums, prepare_github_install,
    save_update_settings, select_update, stage_bundle, verify_sha256,
)
from local_ai.layout import load_height, load_section_sizes, save_height, save_section_sizes

stamp = format_local(1796401680)  # 2026-12-04 16:28:00 UTC
ok('2026-12-04 08:28:00' in stamp, 'a UTC instant prints Pacific time')
ok(not stamp.endswith('Z'), 'the local stamp has no Zulu Z')
ok('PST' in stamp or 'Pacific' in stamp or 'GMT-8' in stamp or '-0800' in stamp, 'the zone is named')
ok(format_duration(1_000, 3_661_000) == '1h 1m 0s', 'duration is hours, minutes, and seconds')
logged = localize_log_text('start 2026-12-04T16:28:00Z end')
ok('08:28:00' in logged and 'T16:28:00Z' not in logged, 'a log line in Zulu time is rewritten')

ref = os.path.join(td, 'spec.md')
open(ref, 'w').write('# Hello\n')
info = read_reference_file(ref)
text = compose_reference('rebuild the site', 'one page', info['name'], info['text'], 'blue header')
ok(text.startswith('AIME REBUILD') and 'one page' in text and 'blue header' in text and 'Hello' in text, 'a spec, a file, and a screenshot become one task')

save_section_sizes([210, 180, 240, 300, 120])
ok(load_section_sizes(5) == [210, 180, 240, 300, 120], 'section heights are remembered')
ok(load_section_sizes(4) != [210, 180, 240, 300, 120], 'a different section count does not reuse the old heights')
save_height('tools.installed_models', 240)
ok(load_height('tools.installed_models', 100) == 240, 'one list height is saved on its own')
save_height('tools.model_results', 360)
ok(load_height('tools.installed_models', 100) == 240 and load_height('tools.model_results', 100) == 360, 'changing one list does not change the other')

ok(is_newer('aime-v1.0.7', '1.0.6') and not is_newer('aime-v1.0.2', '1.0.7'), 'version order follows the numbers')
ok(is_newer('1.0.7.1', '1.0.7') and is_newer('aime-v1.0.7.1', 'aime-v1.0.7'), '1.0.7.1 is newer than 1.0.7')
ok(auto_due('daily', 0, 100) and not auto_due('never', 0, 100) and not auto_due('manual', 0, 100), 'only daily, weekly, and monthly check on their own')
ok(not auto_due('weekly', 1_000, 1_000 + 3 * 86400), 'a weekly check waits the full week')
cfg = save_update_settings({'router': {'marginGB': 3}}, schedule='weekly', last_check=10)
ok(load_update_settings(cfg)['schedule'] == 'weekly' and cfg['router']['marginGB'] == 3, 'the schedule stays in config and other settings stay')
again = save_update_settings(cfg, schedule='monthly')
ok(load_update_settings(again)['schedule'] == 'monthly', 'the schedule is still there after another save')

remotes = [
    {'name': 'flathub', 'url': 'https://dl.flathub.org/repo/'},
    {'name': 'os-images', 'url': 'https://example.invalid/' + ('cyber' + 'deck') + '/repo'},
]
ok(image_remote(remotes)['name'] == 'os-images', 'the image remote is preferred over Flathub')
releases = [
    {'tag_name': 'aime-v1.0.2', 'draft': False, 'body': 'old', 'assets': []},
    {'tag_name': 'aime-v1.0.7', 'draft': True, 'body': 'hidden', 'assets': []},
    {'tag_name': 'v0.3.0-alpha3', 'draft': False, 'body': 'image', 'assets': []},
    {'tag_name': 'aime-v1.0.6', 'draft': False, 'body': 'notes for six', 'assets': [
        {'name': 'AIME-aime-v1.0.6-x86_64.flatpak', 'browser_download_url': 'https://example.invalid/aime.flatpak'},
        {'name': 'SHA256SUMS', 'browser_download_url': 'https://example.invalid/SHA256SUMS'},
    ]},
]
ok(newest_release(releases)['tag_name'] == 'aime-v1.0.6', 'drafts and image tags are not AIME updates')
picked = select_update('1.0.2', remotes, '1.0.7', releases)
ok(picked['source'] == 'flatpak' and picked['newer'] and picked['latest'] == '1.0.7' and 'notes for six' in picked['notes'], 'a configured remote is the install channel')
github = select_update('1.0.2', [{'name': 'flathub', 'url': 'https://dl.flathub.org/repo/'}], '', releases)
ok(github['source'] == 'github' and github['bundle_name'].endswith('.flatpak') and github['newer'], 'GitHub is the fallback')
offline = check_now('1.0.7', lambda: (_ for _ in ()).throw(__import__('updatecheck').Offline('down')), lambda name: '', lambda: (_ for _ in ()).throw(__import__('updatecheck').Offline('down')))
ok(offline['offline'] and offline['message'] == OFFLINE, 'no connection has a clear message')
ok('sudo' not in OFFLINE and 'root' not in offline['message'], 'the offline message does not ask for root')

body = b'aime-bundle'
digest = hashlib.sha256(body).hexdigest()
bundle = os.path.join(td, 'AIME-test.flatpak')
open(bundle, 'wb').write(body)
sums = digest + '  AIME-test.flatpak\n'
ok(parse_sha256sums(sums, bundle) == digest and verify_sha256(bundle, digest), 'a matching sha256 is accepted')
ok(not verify_sha256(bundle, '0' * 64), 'a bad sha256 is rejected')
older = os.path.join(td, 'old.flatpak')
open(older, 'wb').write(b'old')
current, previous = stage_bundle(os.path.join(td, 'updates'), older)
current, previous = stage_bundle(os.path.join(td, 'updates'), bundle)
ok(os.path.isfile(previous) and open(previous, 'rb').read() == b'old', 'the previous bundle is kept')
ok(open(current, 'rb').read() == body, 'the new bundle is the one that would install')
argv = flatpak_bundle_argv(current)
ok(command_is_user_level(argv) and '--user' in argv and '--system' not in argv and 'sudo' not in argv and 'pkexec' not in argv, 'install is user-level Flatpak')
ok(not command_is_user_level(['sudo', 'flatpak', 'install', '--user', current]), 'sudo is refused')
ok(not command_is_user_level(['flatpak', 'install', '--system', current]), 'a system install is refused')

def fake_download(url, dest, timeout=20):
    open(dest, 'wb').write(body)

def fake_fetch(url, timeout=20):
    return sums.encode()

import updatecheck
updatecheck.download_to = fake_download
updatecheck.fetch_bytes = fake_fetch
plan = prepare_github_install({'bundle_url': 'https://example.invalid/a.flatpak', 'sums_url': 'https://example.invalid/SHA256SUMS', 'bundle_name': 'AIME-test.flatpak'}, os.path.join(td, 'data', 'aime'))
ok(plan['verified'] == 'sha256' and command_is_user_level(plan['argv']), 'a confirmed download is checked before install')

page = open(os.path.join(os.path.dirname(__file__), '..', 'desktop', 'local_ai', 'page.py')).read()
ok('maxgb=' in page and 'SearchThread' in page and 'setWordWrap(False)' in page, 'search sends the filters again and the license column does not wrap')
api = open(os.path.join(os.path.dirname(__file__), '..', 'desktop', 'localapi.py')).read()
ok('parts.query' in api, 'the local socket keeps the query string')
gui = open(os.path.join(os.path.dirname(__file__), '..', 'desktop', 'aime_gui.py')).read()
ok('Version 1.0.7.1' in gui and 'Rebuild from reference' in gui and 'Last seen' in gui and 'UpdatePanel' in gui, 'About, chat, jobs, and peers show the 1.0.7 controls')
ok("version: '1.0.7.1'" in open(os.path.join(os.path.dirname(__file__), '..', 'src', 'server.mjs')).read(), 'the service reports 1.0.7.1')
ok(json.load(open(os.path.join(os.path.dirname(__file__), '..', 'package.json')))['version'] == '1.0.7.1', 'package version is 1.0.7.1')

print('PASS aime 1.0.7' if not fails else 'FAIL aime 1.0.7')
sys.exit(1 if fails else 0)
