# AIME 3.0.0: a whole ZIM opens in the full web browser from a local server; fallbacks are the in-app web view, then the 2.9.6 reader.
import os, sys, subprocess
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'desktop'))
from PyQt6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
import library26 as L
calls, said, opened, shown = [], [], [], []
def bg(fn, cb=None):
    try: r, e = fn(), None
    except Exception as ex: r, e = None, ex
    if cb: cb(r, e)
def http_ok(method, path, body=None, timeout=5, confirm=False):
    calls.append((method, path, body)); return {'url': 'http://127.0.0.1:41234/viewer#big_2026-08', 'port': 41234, 'name': 'big_2026-08'}
def http_bad(method, path, body=None, timeout=5, confirm=False):
    calls.append((method, path, body)); raise RuntimeError('no kiwix-serve')
class FakeRun:
    def __init__(self, rc): self.returncode = rc
real_run = subprocess.run
def patch(rc):
    def run(cmd, **kw):
        opened.append(cmd); return FakeRun(rc)
    subprocess.run = run
class PlainDialog:
    def __init__(self, *a, **k): shown.append('plain')
    def exec(self): return 0
class WebDialog(PlainDialog):
    def __init__(self, *a, **k): shown.append('web')
L.ZimDialog, L.ZimWebDialog = PlainDialog, WebDialog
try:
    patch(0); L.open_zim_full(None, http_ok, bg, None, '/library/zim/big_2026-08.zim', 'big', said.append)
    assert calls[-1] == ('POST', '/api/zim/serve', {'file': '/library/zim/big_2026-08.zim'}), calls
    assert opened == [['xdg-open', 'http://127.0.0.1:41234/viewer#big_2026-08']] and not shown, (opened, shown)
    assert 'Opened' in said[-1] and '127.0.0.1' in said[-1], said
    opened.clear(); said.clear(); patch(3); L.open_zim_full(None, http_ok, bg, None, '/library/zim/big_2026-08.zim', 'big', said.append)
    assert shown == ['web'] and 'inside AIME' in said[-1], (shown, said)
    shown.clear(); said.clear(); L.open_zim_full(None, http_bad, bg, None, '/library/zim/big_2026-08.zim', 'big', said.append)
    assert shown == ['plain'] and 'simple reader' in said[-1], (shown, said)
finally:
    subprocess.run = real_run
src = open(os.path.join(HERE, '..', 'desktop', 'librarypage.py')).read()
assert "k == 'zim' and p and not p.startswith('http')" in src and 'L26.open_zim_full(' in src
print('zim full-browser test passed')
