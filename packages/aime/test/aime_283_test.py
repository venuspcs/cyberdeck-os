# AIME 2.8.3 GUI checks: HF cancel + close + too-big warning, firewall line, bot templates
import os, sys, time, json
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'desktop'))
from PyQt6.QtWidgets import QApplication, QWidget, QMessageBox, QPushButton
app = QApplication.instance() or QApplication([])
def spin(cond, n=100):
    for _ in range(n):
        app.processEvents(); time.sleep(0.02)
        if cond(): return True
    return cond()
from local_ai import hfpick
calls = []
def http(m, p, b=None, timeout=5):
    calls.append((m, p, b))
    if p.startswith('/api/hf/files'): return {'files': [{'file': 'small.gguf', 'sizeBytes': 1e9, 'quant': 'Q4', 'fit': True}, {'file': 'huge.gguf', 'sizeBytes': 40e9, 'quant': 'Q8', 'fit': False}], 'mmproj': 0}
    if p == '/api/engine/hf' and m == 'POST':
        for _ in range(200):
            if any(c[1] == '/api/engine/hf/cancel' for c in calls): raise RuntimeError('cancelled')
            time.sleep(0.02)
        return {'file': 'small.gguf', 'got': 1, 'dest': '/x/y.gguf'}
    if p == '/api/engine/hf/cancel': return {'cancelled': ['small.gguf']}
    return []
said = []
d = hfpick.HfPickDialog(None, http, None, 'a/b', said.append)
assert spin(lambda: d.t.rowCount() == 2) and not d.cancel.isEnabled()
# too big: asks first, default is No, and answering No starts nothing
asked = []
class Box:
    def __init__(self, *a, **k): asked.append(a)
    def setDefaultButton(self, b): asked.append(('default', b))
    def setEscapeButton(self, b): pass
    def exec(self): return QMessageBox.StandardButton.No
hfpick.QMessageBox = type('QB', (), {'Icon': QMessageBox.Icon, 'StandardButton': QMessageBox.StandardButton, 'ButtonRole': QMessageBox.ButtonRole, '__new__': lambda c, *a, **k: Box(*a, **k), 'question': staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)})
d.t.selectRow(1); d.download()
assert any('TOO BIG' in str(a) for a in asked) and ('default', QMessageBox.StandardButton.No) in asked and not d.busy and not any(c[1] == '/api/engine/hf' and c[0] == 'POST' for c in calls)
# fits: asks the normal question, starts, Cancel button turns on, Cancel stops it
d.t.selectRow(0); d.download(); assert d.busy and d.cancel.isEnabled() and not d.dl.isEnabled()
d.cancel_download()
assert spin(lambda: not d.busy) and 'cancelled' in d.info.text().lower() and d.dl.isEnabled() and not d.cancel.isEnabled(), d.info.text()
assert any(c[1] == '/api/engine/hf/cancel' and c[2]['file'] == 'small.gguf' for c in calls)
# closing while idle just closes; closing while downloading asks, and both answers work (never locks)
d.reject()
class Ask:
    answer = 'cancel'
    objs = {'Cancel the download': object(), 'Keep downloading in the background': object(), 'Stay here': object()}
    def __init__(self, *a, **k): pass
    def addButton(self, text, role): return Ask.objs[text]
    def setDefaultButton(self, b): pass
    def setEscapeButton(self, b): pass
    def exec(self): pass
    def clickedButton(self): return Ask.objs[{'cancel': 'Cancel the download', 'keep': 'Keep downloading in the background'}[Ask.answer]]
hfpick.QMessageBox = type('QB2', (), {'Icon': QMessageBox.Icon, 'StandardButton': QMessageBox.StandardButton, 'ButtonRole': QMessageBox.ButtonRole, '__new__': lambda c, *a, **k: Ask(*a, **k)})
for answer in ('cancel', 'keep'):
    calls.clear(); Ask.answer = answer
    d3 = hfpick.HfPickDialog(None, http, None, 'a/b', said.append); assert spin(lambda: d3.t.rowCount() == 2)
    d3.busy = True; d3.want = 'small.gguf'; d3.cancel.setEnabled(True)
    d3.reject()   # does not hang
    if answer == 'cancel': assert spin(lambda: any(c[1] == '/api/engine/hf/cancel' for c in calls))
    else: assert d3.bgmode and not any(c[1] == '/api/engine/hf/cancel' for c in calls) and any('background' in s for s in said)
d3.dl_done({'file': 'small.gguf', 'got': 1e9, 'dest': '/x/y.gguf'}, None); assert 'finished' in said[-1]   # a background download still reports when it ends

# firewall line on the Hardware tab
import hardwarepage
class Main(QWidget): pass
hp = hardwarepage.HardwarePage(Main(), lambda *a, **k: {}, lambda fn, cb: None)
hp.show_fw({'firewall': {'ufw': 'active', 'subnets': ['192.' '168.12.0/24'], 'lines': ['sudo ufw allow from 192.' '168.12.0/24 to any port 8770 proto tcp']}})
assert not hp.fw.isHidden() and hp.fw_line.text() == 'sudo ufw allow from 192.' '168.12.0/24 to any port 8770 proto tcp' and 'once' in hp.fw_note.text()
hp.show_fw({'firewall': {'ufw': 'inactive', 'subnets': ['192.' '168.12.0/24'], 'lines': ['x']}}); assert hp.fw.isHidden()
hp.show_fw({'firewall': {'ufw': 'unknown', 'subnets': ['10.' '0.0.0/8'], 'lines': ['sudo ufw allow from 10.' '0.0.0/8 to any port 8770 proto tcp']}}); assert not hp.fw.isHidden() and 'could not tell' in hp.fw_note.text()
hp.show_fw({}); assert hp.fw.isHidden()

# LAN chat state after reopening: On + 'PIN is set' (never the PIN)
hp.show_lan({'enabled': True, 'running': True, 'hasPin': True, 'urls': ['http://x:8770/']}); assert hp.lan_state.text().startswith('On: http://x:8770/') and 'PIN is set' in hp.lan_state.text() and 'PIN is set' in hp.pin.placeholderText()
hp.show_lan({'enabled': True, 'running': False, 'hasPin': True, 'startError': 'port 8770 is busy'}); assert 'starting' in hp.lan_state.text() and 'busy' in hp.lan_state.text() and 'PIN is set' in hp.lan_state.text()
hp.show_lan({'enabled': False, 'running': False, 'hasPin': False}); assert hp.lan_state.text().startswith('Off') and 'no PIN yet' in hp.lan_state.text()

# Repair mode only on a live boot
hp.set_live({'live': True}); assert not hp.repair_box.isHidden()
hp.set_live({'live': False}); assert hp.repair_box.isHidden()
hp.set_live({'live': True}); hp.set_live(None, RuntimeError('x')); assert hp.repair_box.isHidden()
hp.set_live({}); assert hp.repair_box.isHidden()
hp2 = hardwarepage.HardwarePage(Main(), lambda *a, **k: {}, lambda fn, cb: None); assert hp2.repair_box.isHidden(), 'hidden until AIME says live boot'

# Library tab: resizable results box + Check drives with live status and log
import librarypage
from sectionresize import VerticalSection
def lhttp(m, p, b=None, timeout=5): return {'drives': [{'kind': 'nvme', 'model': 'Test SSD', 'name': 'nvme0n1', 'sizeGB': 1000}], 'cache': {'files': 2, 'bytes': 2048}, 'advice': '', 'modelsOn': {'kind': 'nvme', 'name': 'nvme0n1'}, 'items': []}
held = []
def lbg(fn, cb): held.append((fn, cb))
lp = librarypage.LibraryPage(None, lhttp, lbg, lambda u: None)
assert isinstance(lp.table_section, VerticalSection) and lp.table_section.grip is not None, 'the results box has a drag grip like the other tabs'
lp.table_section.apply_height(500); assert lp.table_section.height() == 500; lp.table_section.apply_height(10); assert lp.table_section.height() >= 88
held.clear(); lp._checking = False; lp.drive_btn.setEnabled(True)
lp.load_drives()
assert lp.drives.text() == 'Checking drives…' and not lp.drive_btn.isEnabled() and 'Checking drives' in lp.drive_log.toPlainText() and lp.drive_timer.isActive()
lp.load_drives(); assert len(held) == 1, 'a second click while checking does nothing'
lp.drive_tick(); assert 'Checking drives… 1 s' in lp.drives.text()
fn, cb = held[0]; cb(fn(), None)
t = lp.drive_log.toPlainText(); assert 'Found NVME Test SSD' in t and 'Done: 1 drive checked' in t and lp.drive_btn.isEnabled() and not lp.drive_timer.isActive() and 'Test SSD' in lp.drives.text()
held.clear(); lp.load_drives(); fn, cb = held[0]; r = fn(); r['history'] = {'files': 7, 'bytes': 5000, 'parts': [{'name': 'Jobs', 'files': 3, 'bytes': 900}]}; r['cache'] = {'files': 0, 'bytes': 0}; cb(r, None)
assert 'Chat history, memory and jobs: 7 files' in lp.drives.text() and 'Engine chat cache' in lp.drives.text() and 'Chat Cache: 0' not in lp.drives.text() and 'Jobs: 3 files' in lp.drive_log.toPlainText()
held.clear(); lp.load_drives(); held[0][1](None, 'HTTP 500'); assert 'FAILED: HTTP 500' in lp.drive_log.toPlainText() and 'failed' in lp.drives.text() and lp.drive_btn.isEnabled()

# llama.cpp engine: model search -> file picker -> downloaded model ready to Start
import library26
disc = {'rows': [{'model': 'unsloth/Qwen3-8B-GGUF', 'source': 'huggingface', 'sizeGB': 5.0, 'quant': 'Q4_K_M', 'license': 'apache-2.0', 'fit': True}, {'model': 'big/Huge-GGUF', 'source': 'huggingface', 'sizeGB': 80, 'quant': 'Q8', 'fit': False}, {'model': 'qwen3:8b', 'source': 'ollama', 'sizeGB': 5, 'fit': True}], 'offline': False}
eh = lambda m, p, b=None, timeout=5: disc if p.startswith('/api/discover') else {'files': [{'file': 'q.gguf', 'sizeBytes': 5e9, 'quant': 'Q4', 'fit': True}], 'mmproj': 0}
msgs = []; got = []
sd = library26.EngineSearchDialog(None, eh, msgs.append, got.append)
sd.q.setText('qwen'); sd.search()
assert spin(lambda: sd.t.rowCount() == 2), 'only Hugging Face GGUF rows (not Ollama ones)'
assert sd.t.item(0, 0).text() == 'unsloth/Qwen3-8B-GGUF' and sd.go.isEnabled()
sd.fit.setChecked(True); assert sd.t.rowCount() == 1
sd.fit.setChecked(False)
sd.pick(); assert 'Select a model' in sd.note.text()
panel = library26.EnginePanel(eh, None)
assert any(isinstance(w, QPushButton) and w.text() == 'Search GGUF models…' for w in panel.findChildren(QPushButton))
panel.downloaded({'dest': '/x/models/unsloth__Qwen3-8B-GGUF__q.gguf'}); assert panel.model.currentText() == 'gguf:unsloth__Qwen3-8B-GGUF__q.gguf' and 'press Start' in panel.state.text()
assert panel.start_target(panel.model.currentText()) == {'gguf': 'unsloth__Qwen3-8B-GGUF__q.gguf'}
d9 = hfpick.HfPickDialog(None, eh, None, 'a/b', print, got.append); d9.dl_done({'file': 'q.gguf', 'got': 5e9, 'dest': '/x/y.gguf'}, None); assert got and got[-1]['dest'] == '/x/y.gguf'

# Create New Bot examples
import botspage
assert 3 <= len(botspage.TEMPLATES) <= 5
names = [t['name'] for t in botspage.TEMPLATES]; assert not set(names) & {'X Drafts', 'Scam Hunter', 'Local News', 'Stock Tracker', 'Crypto Watch'}
for t in botspage.TEMPLATES: assert t['name'] and t['description'] and len(t['prompt']) > 250 and 'Rules' in t['prompt'], t['name']
dlg = botspage.BotDialog(None, None, [])
i = dlg.tpl.findText('Scam Checker', __import__('PyQt6.QtCore', fromlist=['Qt']).Qt.MatchFlag.MatchStartsWith); dlg.tpl.setCurrentIndex(i)
v = dlg.value(); assert v['name'] == 'Scam Checker' and v['web'] is True and 'warning signs' in v['prompt'] and v['description']
dlg.tpl.setCurrentIndex(dlg.tpl.findText('Homestead', __import__('PyQt6.QtCore', fromlist=['Qt']).Qt.MatchFlag.MatchStartsWith)); v = dlg.value(); assert v['name'] == 'Homestead Helper' and v['web'] is False
ed = botspage.BotDialog(None, {'id': 'abc', 'name': 'Mine', 'prompt': 'p'}, []); assert ed.value()['name'] == 'Mine'   # editing never overwritten by examples
src = open(os.path.join(HERE, '..', 'desktop', 'aime_gui.py')).read(); assert 'Version 2.8.7' in src
print('aime_283_test ok')
