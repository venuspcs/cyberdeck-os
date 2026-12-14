# AIME 2.7.1 GUI checks: engine status text, PDF reader, Nomad dialog, Optane picker, version.
import os, sys
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'desktop'))
from PyQt6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
import library26 as L
p = L.EnginePanel(lambda *a, **k: {}, lambda fn, cb=None: None)
t = p.show_text({'binary': True, 'ready': True, 'model': 'llama3.2:3b', 'mode': 'gpu', 'gpu': {'device': 'NVIDIA GeForce RTX 3060 Ti', 'layers': 'all', 'usesGpu': True}, 'cache': {'tier': 'nvme', 'files': 1}})
assert 'NVIDIA GeForce RTX 3060 Ti' in t and 'layers on GPU: all' in t, t
assert 'GPU found: X' in p.show_text({'binary': True, 'ready': False, 'gpu': {'device': 'X'}, 'cache': {}})
assert p.start_target('gguf:a.gguf') == {'gguf': 'a.gguf'} and p.start_target('qwen3:8b') == {'model': 'qwen3:8b'}
assert L.pdf_available() is True
d = L.NomadDialog(None, lambda *a, **k: {}, lambda fn, cb=None: None)
d.show_rows({'dir': '/h/AIME-Library', 'results': [{'title': 'Medicine', 'sizeBytes': 2 * 1024**3, 'articles': 7, 'name': 'm', 'url': 'https://download.kiwix.org/zim/m.zim'}]}, None)
assert d.t.rowCount() == 1 and '2 GB' in d.t.item(0, 1).text()
assert L.human(1536) == '2 KB'
lp = open(os.path.join(HERE, '..', 'desktop', 'librarypage.py')).read(); assert 'Pick Optane folder' in lp and 'Get libraries' in lp and 'PdfDialog' in lp
src = open(os.path.join(HERE, '..', 'desktop', 'aime_gui.py')).read(); assert 'Version 3.0.0' in src
print('aime_270_test ok')
