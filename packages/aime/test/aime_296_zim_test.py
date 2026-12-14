# AIME 2.9.6: the Library opens a whole ZIM in the in-app viewer (no xdg-open), reading in place through the service API.
import os, sys
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'desktop'))
from PyQt6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
import library26 as L
calls = []
def http(method, path, body=None, timeout=5, confirm=False):
    calls.append(path)
    if path.startswith('/api/zim/open'):
        return {'name': 'big.zim', 'size': 1341548037, 'articles': 331, 'mainPath': 'index.html', 'mainTitle': 'Home', 'mainHtml': '<h1>Home page</h1><p><a href="../w/Water.html">Water</a></p><img src="x.png">'}
    if path.startswith('/api/zim/search'):
        return {'results': [{'title': 'Water Module', 'path': 'w/Water.html'}]}
    if path.startswith('/api/zim/article'):
        return {'title': 'Water', 'path': 'w/Water.html', 'html': '<h1>Water article</h1>'}
    return {}
def bg(fn, cb=None):
    try: r, e = fn(), None
    except Exception as ex: r, e = None, ex
    if cb: cb(r, e)
d = L.ZimDialog(None, http, bg, '/library/zim/big.zim', 'big')
assert calls[0].startswith('/api/zim/open?file=%2Flibrary%2Fzim%2Fbig.zim'), calls
assert 'big.zim' in d.info.text() and '1.3 GB' in d.info.text() and 'read in place' in d.info.text(), d.info.text()
assert 'Home page' in d.view.toPlainText() and d.home_btn.isEnabled()
d.q.setText('Water'); d.search(); assert d.results.count() == 1 and calls[-1].startswith('/api/zim/search?file=%2Flibrary%2Fzim%2Fbig.zim&q=Water'), calls
d.pick(d.results.item(0)); assert 'Water article' in d.view.toPlainText() and d.cur == 'w/Water.html'
d.cur = 'index.html'; d.load('w/x.html')
from PyQt6.QtCore import QUrl
d.cur = 'a/b/index.html'; d.link(QUrl('../c/Page%20One.html#frag')); assert calls[-1].endswith('path=a%2Fc%2FPage+One.html'), calls[-1]
d.link(QUrl('https://example.com')); assert 'External links' in d.info.text()
src = open(os.path.join(HERE, '..', 'desktop', 'librarypage.py')).read(); assert "k == 'zim' and p and not p.startswith('http')" in src and 'L26.open_zim_full(' in src   # 3.0.0: the row now opens the full-browser path first; ZimDialog stays the fallback
print('library zim viewer test passed')
