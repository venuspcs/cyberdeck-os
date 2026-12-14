# AIME 2.8.2 GUI checks: Hugging Face dialog never crashes, Create New Bot
import os, sys, time
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'desktop'))
from PyQt6.QtWidgets import QApplication, QWidget
app = QApplication.instance() or QApplication([])
from local_ai import hfpick
def boom(*a, **k): raise RuntimeError('HTTP 400')
d = hfpick.HfPickDialog(None, boom, None, 'DavidAU/x', print)
for _ in range(50):
    app.processEvents(); time.sleep(0.02)
    if 'Could not list' in d.info.text(): break
assert 'Could not list the files' in d.info.text(), d.info.text()
d.show_files({'error': 'Hugging Face said HTTP 404'}, None); assert '404' in d.info.text()
d.show_files(None, None); assert 'no answer' in d.info.text()
d.dl_done(None, None); assert 'FAILED' in d.info.text()
d._back._call(lambda r, e: 1 / 0, None, None)   # a broken callback is caught, not fatal
ok_http = lambda m, p, b=None, timeout=5: {'files': [{'file': 'a-IQ4_XS.gguf', 'sizeBytes': 1e9, 'quant': 'IQ4_XS', 'fit': True}], 'mmproj': 0}
d2 = hfpick.HfPickDialog(None, ok_http, None, 'a/b', print)
for _ in range(50):
    app.processEvents(); time.sleep(0.02)
    if d2.t.rowCount(): break
assert d2.t.rowCount() == 1, d2.info.text()
import botspage
class Main(QWidget):
    def __init__(self): super().__init__(); self.calls = []
    def run_bg_http(self, m, p, b, t, cb): self.calls.append((m, p, b)); cb({'bots': [{'id': 'abc123', 'name': 'Garden Helper', 'description': 'zone 8b', 'web': True}], 'models': [{'name': 'qwen3:8b', 'sizeGB': 5.2}]} if p == '/api/bots' and m == 'GET' else {}, None)
    def goto(self, k): pass
mn = Main(); bp = botspage.BotsPage(mn, lambda u: None)
assert ('GET', '/api/bots', None) in mn.calls and len(bp.my_bots) == 1 and bp.mine.count() == 1
dlg = botspage.BotDialog(None, {'id': 'abc123', 'name': 'Garden Helper', 'prompt': 'Be nice', 'web': True, 'model': 'qwen3:8b'}, bp.models)
v = dlg.value(); assert v['id'] == 'abc123' and v['web'] and v['model'] == 'qwen3:8b' and v['prompt'] == 'Be nice'
bp.run_mine(bp.my_bots[0], 'tomatoes', botspage.RunView(mn, botspage.QTextBrowser())); c = mn.calls[-1]; assert c[:2] == ('POST', '/api/bots/run') and c[2]['bot'] == 'abc123' and c[2]['input'] == 'tomatoes' and c[2]['runId']
src = open(os.path.join(HERE, '..', 'desktop', 'aime_gui.py')).read(); assert 'sys.excepthook' in src and 'Version 3.0.0' in src
print('aime_281_test ok')
