"""Offscreen Qt: Accept All on the license prompt, and the storage row. Skips without PyQt6."""
import os, sys, tempfile
try:
    import PyQt6  # noqa
except ImportError:
    print('SKIP local ai gui test (PyQt6 not installed)'); sys.exit(0)

td = tempfile.mkdtemp()
os.environ.update(
    QT_QPA_PLATFORM='offscreen', AIME_GUI_NOSINGLE='1',
    AIME_CONFIG_DIR=td + '/cfg', XDG_DATA_HOME=td + '/data', XDG_CONFIG_HOME=td + '/config', HOME=td,
    OLLAMA_HOST='127.0.0.1:1',
)
os.makedirs(td + '/cfg', exist_ok=True)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'desktop'))

from PyQt6.QtWidgets import QApplication, QDialog, QMessageBox
app = QApplication([])
from local_ai.page import ACCEPT_ALL, LicenseDialog, LocalAiPage, row_checkbox
from local_ai.catalog import offerings, special_note
import local_ai.page as page

fails = 0

def ok(c, m):
    global fails
    print(('ok   ' if c else 'FAIL ') + m)
    fails += 0 if c else 1

tools = offerings({'ram_mb': 32000, 'disk_free_bytes': 10**12, 'gpus': [], 'best_vram_mb': 0, 'nvidia': False, 'rtx30plus': False, 'cpu_only': True, 'cpu': 'test', 'cpus': 4})
by_id = {t['id']: t for t in tools}
qwen = by_id['ollama-qwen3-4b']
yue = by_id['yue2-light-weights']
ok('CC BY-NC' in special_note(yue) or 'Non-commercial' in special_note(yue), 'YuE weights carry a non-commercial flag')
ok(special_note(qwen) == '', 'an Apache model is not flagged as special terms')

one = LicenseDialog(None, qwen)
ok(one.accept_all is None, 'a single tool keeps Accept and Skip, with no Accept All')
one.close()

batch = LicenseDialog(None, qwen, remaining=[yue, by_id['piper-default-voice']])
batch.show()
ok(batch.accept_all is not None and batch.accept_all.text() == 'Accept All', 'Accept All sits on the license prompt')
ok(batch.accept_all.isDefault(), 'Accept All is the default button')
shown = batch.specials.text()
ok('YuE' in shown and ('CC BY-NC' in shown or 'Non-commercial' in shown), 'YuE special terms are visible even when another license is on screen')
batch.accept_all.click()
app.processEvents()
ok(batch.result() == ACCEPT_ALL, 'Accept All returns the batch result, not a plain accept')

# One click accepts the current tool and every remaining ticked tool, in one install job.
w = LocalAiPage()
w.show()
app.processEvents()
wanted = ['ollama-qwen3-4b', 'yue2-light-weights']
for i, t in enumerate(w.tools):
    chk = row_checkbox(w.table.cellWidget(i, 0))
    if t['id'] in wanted:
        chk.setChecked(True)
    size = w.table.item(i, 3).text()
    if t['id'] == 'ollama-qwen3-4b':
        ok('free' in size, f'free space is shown next to the size ({size})')

calls = []
def fake_exec(self):
    calls.append((self.tool['id'], [t['id'] for t in self.remaining], self.specials.text()))
    self.done(ACCEPT_ALL)
    return self.result()
page.LicenseDialog.exec = fake_exec
got = {}
def fake_install(tools, selected, accepted, log=None, model_for_cline=None, **_k):
    got['selected'] = list(selected)
    got['accepted'] = list(accepted)
    if log:
        log('installed ' + ', '.join(accepted))
    return {i: {'id': i, 'kind': 'ollama-model'} for i in accepted}
page.install_selected = fake_install
w.install_ticked()
w.worker.wait(5000)
app.processEvents()
ok(len(calls) == 1, 'Accept All does not open another license prompt')
ok(got.get('accepted') == wanted and got.get('selected') == wanted, f'each ticked license is recorded in one job ({got})')
ok(w.worker is not None, 'the batch is a single install thread')

# Accept (not Accept All) still walks the remaining tools one by one.
w2 = LocalAiPage()
for i, t in enumerate(w2.tools):
    chk = row_checkbox(w2.table.cellWidget(i, 0))
    chk.setChecked(t['id'] in wanted)
seq = {'n': 0}
def step_exec(self):
    seq['n'] += 1
    self.done(QDialog.DialogCode.Accepted if seq['n'] == 1 else QDialog.DialogCode.Rejected)
    return self.result()
page.LicenseDialog.exec = step_exec
got2 = {}
def fake_install2(tools, selected, accepted, log=None, model_for_cline=None, **_k):
    got2['accepted'] = list(accepted)
    return {i: {'id': i} for i in accepted}
page.install_selected = fake_install2
w2.install_ticked()
w2.worker.wait(5000)
app.processEvents()
ok(seq['n'] == 2, 'a plain Accept still shows the next license')
ok(got2.get('accepted') == ['ollama-qwen3-4b'], f'a skipped license is not recorded ({got2})')

# Storage row is on the Local AI page. The move confirm is one question, not one per tool.
ok(hasattr(w, 'storage_label') and w.storage_label.text(), 'Local AI storage is shown on the tab')
ok('per item' not in (getattr(page, 'MOVE_CONFIRM', '') or '').lower(), 'the move confirm is not a per-item choice')
ok('all' in page.MOVE_CONFIRM.lower(), 'the confirm covers every download')

# Installed rows: words plus a check, checkbox off, Reinstall button. A missing file is not "Installed".
from PyQt6.QtWidgets import QPushButton
from local_ai import install as inst
art = os.path.join(td, 'data', 'aime', 'tools', 'YuE2.AppImage')
os.makedirs(os.path.dirname(art), exist_ok=True)
open(art, 'wb').write(b'app')
inst.save_state({'yue2-studio': {'id': 'yue2-studio', 'name': 'YuE2 Studio', 'kind': 'yue2', 'path': art, 'version': '5.0.0'}})
w3 = LocalAiPage()
ok('yue2-studio' not in [t['id'] for t in w3.tools], 'an installed tool is hidden from Tools and listed under Installed Tools')
ok(any(row['id'] == 'yue2-studio' for row in w3.installed_rows), 'the installed tool is in Installed Tools')
w3.tool_show_installed.setChecked(True)
app.processEvents()
row = next(i for i, t in enumerate(w3.tools) if t['id'] == 'yue2-studio')
label = w3.table.item(row, 1).text()
ok('Installed' in label and '5.0.0' in label and '✓' in label, f'installed row says so in words ({label})')
box = row_checkbox(w3.table.cellWidget(row, 0))
ok(box is not None and (not box.isEnabled()) and (not box.isChecked()), 'an installed tool is unticked and its checkbox is off')
ok(any(b.text() == 'Reinstall' for b in w3.table.cellWidget(row, 0).findChildren(QPushButton)), 'Reinstall is a button, not only a color')
qwen_row = next(i for i, t in enumerate(w3.tools) if t['id'] == 'ollama-qwen3-4b')
ok(qwen_row < row, 'installed tools are grouped after tools that are not installed')
inst.save_state({'yue2-studio': {'id': 'yue2-studio', 'kind': 'yue2', 'path': art + '.missing', 'version': '5.0.0'}})
w4 = LocalAiPage()
row = next(i for i, t in enumerate(w4.tools) if t['id'] == 'yue2-studio')
ok('Installed' not in (w4.table.item(row, 1).text() or '') or 'not found' in (w4.table.item(row, 1).text() or ''), 'a recorded install with no file is not marked installed')
ok('Listed as installed, not found' in (w4.table.item(row, 1).text() or ''), 'a failed verify says the row was listed, not found')
inst.save_state({'yue2-studio': {'id': 'yue2-studio', 'kind': 'yue2', 'path': art, 'version': '1.0.0'}})
w5 = LocalAiPage()
w5.tool_show_installed.setChecked(True)
app.processEvents()
row = next(i for i, t in enumerate(w5.tools) if t['id'] == 'yue2-studio')
text = w5.table.item(row, 1).text()
box = row_checkbox(w5.table.cellWidget(row, 0))
ok('Installed' in text and 'Update available' in text, f'an older install offers an update in words ({text})')
ok(box.isEnabled() and box.text() == 'Update' and not box.isChecked(), 'Update is an enabled, unticked control')

# Real window startup: JARVIS moves pages into a stack. Other pages must not stay visible,
# and badges must be applied from installed.json plus the local Ollama tags.
import json, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from PyQt6.QtWidgets import QLabel
class Tags(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        body = json.dumps({'models': [
            {'name': 'qwen3:8b'}, {'name': 'qwen3:4b:latest'},
            {'name': 'llama3.2:3b'}, {'name': 'qwen3.8:27b-q4_K_M'},
        ]}).encode()
        self.send_response(200); self.send_header('content-length', str(len(body))); self.end_headers(); self.wfile.write(body)
srv = ThreadingHTTPServer(('127.0.0.1', 0), Tags)
threading.Thread(target=srv.serve_forever, daemon=True).start()
inst.OLLAMA = f'127.0.0.1:{srv.server_port}'
tools_root = os.path.join(td, 'data', 'aime', 'tools')
os.makedirs(os.path.join(tools_root, 'hermes'), exist_ok=True)
yue_app = os.path.join(tools_root, 'YuE2-Studio-5.0.0-linux-x86_64.AppImage')
open(yue_app, 'wb').write(b'app')
marker = os.path.join(tools_root, 'yue2-light-accepted.json')
open(marker, 'w').write('{}')
hermes = os.path.join(tools_root, 'hermes', 'run-hermes-local.sh')
open(hermes, 'w').write('#!/bin/sh\n')
inst.save_state({
    'ollama-qwen3-8b': {'id': 'ollama-qwen3-8b', 'kind': 'ollama-model', 'model': 'qwen3:8b'},
    'ollama-qwen3-4b': {'id': 'ollama-qwen3-4b', 'kind': 'ollama-model', 'model': 'qwen3:4b'},
    'ollama-llama32-3b': {'id': 'ollama-llama32-3b', 'kind': 'ollama-model', 'model': 'llama3.2:3b'},
    'ollama-qwen38-27b': {'id': 'ollama-qwen38-27b', 'kind': 'ollama-model', 'model': 'qwen3.8:27b-q4_K_M'},
    'piper-default-voice': {'id': 'piper-default-voice', 'kind': 'piper-voice'},
    'yue2-studio': {'id': 'yue2-studio', 'kind': 'yue2', 'path': yue_app, 'version': '5.0.0'},
    'yue2-light-weights': {'id': 'yue2-light-weights', 'kind': 'yue2-weights', 'marker': marker},
    'hermes-local': {'id': 'hermes-local', 'kind': 'hermes', 'path': hermes},
})
import aime_gui
aime_gui.DISP = aime_gui.Dispatcher()
main = aime_gui.Main(); main.show(); main.timer.stop()
def pump(n=20):
    for _ in range(n): app.processEvents()
pump()
main.tabs.setCurrentWidget(main.tools_page); pump()
ok(not main.pj_model.isVisible() and not main.pj_excl.isVisible(), 'tabbed Local AI hides the Projects form')
main.set_jarvis(True, persist=False, goto='tools'); pump(30)
host = main.tools_page
ok(host.isVisible(), 'Local AI is the visible page after startup')
ok(main.p_which.isHidden(), 'the suggestion box is hidden until a job offers a model')

def covers(widget, page):
    if not widget.isVisible() or widget is page or page.isAncestorOf(widget):
        return False
    wr = widget.rect(); wr.moveTopLeft(widget.mapToGlobal(wr.topLeft()))
    pr = page.rect(); pr.moveTopLeft(page.mapToGlobal(pr.topLeft()))
    return wr.intersects(pr) and widget.width() > 4 and widget.height() > 4

hit = [lab.text() for lab in main.findChildren(QLabel) if lab.text() in ('Project', 'Model', 'Run on', 'Exclude') and covers(lab, host)]
ok(not hit, f'Local AI page has no overlapping foreign labels ({hit})')
ok(not main.pj_model.isVisible() and not main.pj_run.isVisible() and not main.c_model.isVisible(), 'Projects and chat controls stay hidden on Local AI')

host.tool_show_installed.setChecked(True)
app.processEvents()

def row_of(tid):
    i = next(i for i, t in enumerate(host.tools) if t['id'] == tid)
    return host.table.item(i, 1).text(), row_checkbox(host.table.cellWidget(i, 0))

for tid in ('ollama-qwen3-8b', 'ollama-qwen3-4b', 'ollama-llama32-3b', 'ollama-qwen38-27b', 'yue2-studio', 'yue2-light-weights', 'hermes-local'):
    text, box = row_of(tid)
    ok('✓' in text and 'Installed' in text and 'not found' not in text, f'{tid} is badged after the real window starts ({text})')
    ok(box is not None and not box.isEnabled() and not box.isChecked(), f'{tid} checkbox is off')
text, box = row_of('piper-default-voice')
ok('Listed as installed, not found' in text and box.isEnabled(), f'piper with no voice file is listed, not dropped ({text})')
ok(main.b_add_peer.text() == 'Add peer…' and main.b_scan.text() == 'Scan network', 'Peers page can add and scan')
ok(main.p_lan.isChecked() is False, 'LAN access is off until the user turns it on')
for key in list(main.jv.shell.keys):
    main.jv.shell.select(key); pump(6)
    page = main.jv.shell.stack.currentWidget()
    leaked = []
    for w in (main.pj_model, main.pj_excl, main.pt, main.tools_page.table, main.c_model):
        if w is page or page.isAncestorOf(w): continue
        if covers(w, page): leaked.append(type(w).__name__)
    ok(not leaked, f'{key} hides widgets from other pages ({leaked})')
srv.shutdown()

print('PASS local_ai_gui' if not fails else 'FAIL local_ai_gui')
sys.exit(1 if fails else 0)
