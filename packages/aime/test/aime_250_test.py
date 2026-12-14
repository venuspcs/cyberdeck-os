# AIME 2.5.0 GUI checks: Library tab in A-Z order, About first, version, flashing donations.
import os, re, sys
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'desktop'))
src = open(os.path.join(HERE, '..', 'desktop', 'aime_gui.py')).read()
keys = re.search(r"PAGE_KEYS = (\[[^\]]*\])", src).group(1)
keys = eval(keys)
assert keys[0] == 'chat' and 'library' in keys
labels = {'about': 'About', 'bots': 'Bots', 'hardware': 'Hardware', 'jobs': 'Jobs', 'library': 'Library', 'tools': 'Local AI', 'peers': 'Peers', 'projects': 'Projects', 'settings': 'Settings'}
order = [labels[k] for k in keys[1:]]
assert order == sorted(order), order
assert "'Library': 'library'" in src
assert "PAGE_KEYS.index('about')" in src, 'opens to About'
assert "Version 2.8.7 (private test build)" in src and "UpdatePanel('2.8.7'" in src
assert "_don_timer" in src and "addPermanentWidget(sb)" in src, 'flashing donations and status-bar Donate'
from PyQt6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
import librarypage as lp
import library26; library26.media_available = lambda: False   # 2.6.0: built-in player is modal; test the hand-off path
assert lp.human_size(1536) == '2 KB' and lp.human_size(5 * 1024**3) == '5.0 GB'
assert lp.library_query('first aid', 'kb') == '/api/library?q=first+aid&kind=kb'
calls = []
page = lp.LibraryPage(None, lambda *a, **k: calls.append(a), lambda fn, cb=None: None, lambda u: calls.append(('open', u)))
page.show_results({'counts': {'music': 2, 'zim': 1}, 'roots': ['/library/nomad/storage'], 'total': 3, 'results': [{'k': 'music', 't': 'Hurt', 's': 2048, 'p': '/m/Hurt.mp3'}], 'zim': [{'title': 'Tourniquet', 'link': 'http://127.0.0.1:8090/x'}]}, None)
assert page.table.rowCount() == 2 and '3 items' in page.info.text()
page.open_row(0, 0); assert calls[-1] == ('open', 'file:///m/Hurt.mp3')
page.open_row(1, 0); assert calls[-1] == ('open', 'http://127.0.0.1:8090/x')
page.show_drives({'drives': [{'kind': 'nvme', 'model': 'FireCuda', 'sizeGB': 2000}], 'cache': {'files': 1, 'bytes': 100}, 'advice': ''}, None)
assert 'NVME' in page.drives.text()
print('aime_250_test ok')
