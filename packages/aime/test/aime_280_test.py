# AIME 2.8.0 GUI checks
import os, sys, time
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'desktop'))
from PyQt6.QtWidgets import QApplication, QTableWidget, QTableWidgetItem, QWidget, QVBoxLayout, QLabel
from PyQt6.QtCore import Qt
app = QApplication.instance() or QApplication([])
import copyable, hardwarepage, firstpaths, botspage
w = QWidget(); v = QVBoxLayout(w); t = QTableWidget(2, 2); t.setItem(0, 0, QTableWidgetItem('qwen3:8b')); t.setItem(0, 1, QTableWidgetItem('5 GB')); l = QLabel('status'); v.addWidget(t); v.addWidget(l)
copyable.install(w); assert t.contextMenuPolicy() == Qt.ContextMenuPolicy.CustomContextMenu and l.textInteractionFlags() & Qt.TextInteractionFlag.TextSelectableByMouse
assert copyable.table_rows(t, [0]) == ['qwen3:8b\t5 GB'] and copyable.name_of(t, 0) == 'qwen3:8b'
assert 'busy 30%' in hardwarepage.gpu_text([{'name': 'RTX', 'tempC': 50, 'usePct': 30, 'memUsedMiB': 1, 'memTotalMiB': 8192}])
assert 'Write 500' in hardwarepage.speed_text({'writeMBs': 500, 'readMBs': 900, 'random4kIOPS': 1000, 'dir': '/x'})
p = hardwarepage.HardwarePage(None, lambda *a, **k: {}, lambda fn, cb=None: None); assert p.out.isReadOnly()
assert isinstance(firstpaths.drive_choices('nobody-xyz'), list)
assert 'Scam Hunter' in botspage.WEB_BOTS and 'Sources checked' in botspage.bot_text({'answer': 'ok', 'sources': [{'title': 'X', 'where': 'https://x.com/a'}]})
sys.path.insert(0, os.path.join(HERE, '..', 'desktop', 'jarvis', 'voice'))
src = open(os.path.join(HERE, '..', 'desktop', 'jarvis', 'voice', 'worker.py')).read()
assert 'echo-cancel' in src and 'def is_echo' in src and "not self.cfg.get('bargeIn', False)" in src
ns = {}; exec(compile(src.split('def pron(t):')[0].split('\ndef _words')[1].join(['\ndef _words', '']) if False else 'import re, time\n' + 'def _words' + src.split('def _words')[1].split('def pron(t):')[0], 'w', 'exec'), ns)
assert ns['is_echo']('hi this is my voice', [(time.time(), 'Hi, this is my voice.')]) and not ns['is_echo']('what time is it', [(time.time(), 'Hi, this is my voice.')])
cfg = open(os.path.join(HERE, '..', 'desktop', 'jarvis', 'cfg.py')).read(); assert "'wake': False" in cfg and "'pushToTalk': True" in cfg and "'bargeIn': False" in cfg
rt = open(os.path.join(HERE, '..', 'desktop', 'jarvis', 'runtime.py')).read(); assert 'play_only=True' in rt and "('hardware', 'HARDWARE')" in rt
g = open(os.path.join(HERE, '..', 'desktop', 'aime_gui.py')).read(); assert "'bots', 'hardware', 'jobs'" in g and 'Version 3.0.0' in g
la = open(os.path.join(HERE, '..', 'desktop', 'local_ai', 'page.py')).read(); assert 'Download FAILED' in la and 'see files' in la and 'pick_hf_file' in la
from local_ai import hfpick; d = hfpick.HfPickDialog(None, lambda *a, **k: {}, lambda fn, cb=None: None, 'a/b', print)
d.show_files({'files': [{'file': 'M-IQ4_XS.gguf', 'sizeBytes': 15e9, 'quant': 'IQ4_XS', 'fit': False, 'why': 'needs 18 GB'}], 'mmproj': 1}, None)
assert d.t.rowCount() == 1 and d.t.item(0, 1).text() == '15.00 GB' and d.t.item(0, 3).text() == 'too big'
d.dl_done({'error': 'HTTP 404'}, None); assert 'FAILED' in d.info.text()
print('aime_280_test ok')
