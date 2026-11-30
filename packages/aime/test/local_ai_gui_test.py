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
ok('Installed' not in (w4.table.item(row, 1).text() or ''), 'a recorded install with no file is not marked installed')
inst.save_state({'yue2-studio': {'id': 'yue2-studio', 'kind': 'yue2', 'path': art, 'version': '1.0.0'}})
w5 = LocalAiPage()
row = next(i for i, t in enumerate(w5.tools) if t['id'] == 'yue2-studio')
text = w5.table.item(row, 1).text()
box = row_checkbox(w5.table.cellWidget(row, 0))
ok('Installed' in text and 'Update available' in text, f'an older install offers an update in words ({text})')
ok(box.isEnabled() and box.text() == 'Update' and not box.isChecked(), 'Update is an enabled, unticked control')

print('PASS local_ai_gui' if not fails else 'FAIL local_ai_gui')
sys.exit(1 if fails else 0)
