# AIME 2.6.0 GUI checks: EPUB reader, research view, engine panel, version.
import os, sys, tempfile, zipfile
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'desktop'))
from PyQt6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
import library26 as L
d = tempfile.mkdtemp(); ep = os.path.join(d, 'book.epub')
with zipfile.ZipFile(ep, 'w') as z:
    z.writestr('mimetype', 'application/epub+zip')
    z.writestr('META-INF/container.xml', '<container><rootfiles><rootfile full-path="OEBPS/content.opf"/></rootfiles></container>')
    z.writestr('OEBPS/content.opf', '<package><manifest><item id="c1" href="ch1.xhtml" media-type="application/xhtml+xml"/><item id="c2" href="ch%202.xhtml"/></manifest><spine><itemref idref="c1"/><itemref idref="c2"/></spine></package>')
    z.writestr('OEBPS/ch1.xhtml', '<html><head><title>Chapter One</title></head><body><p>Boil water.</p><img src="x.png"/></body></html>')
    z.writestr('OEBPS/ch 2.xhtml', '<html><head><title>Chapter Two</title></head><body><p>Store it.</p></body></html>')
ch = L.epub_chapters(ep)
assert [c[0] for c in ch] == ['Chapter One', 'Chapter Two'], ch
assert '<img' not in ch[0][1]
r = L.ReaderDialog(None, 'Book', ch); assert r.pick.count() == 2 and 'Boil water' in r.view.toPlainText()
r.pick.setCurrentIndex(1); assert 'Store it' in r.view.toPlainText()
h = L.research_html({'answer': 'Boil 1 minute [1].', 'sources': [{'n': 1, 'title': 'Water', 'where': '/w', 'cited': True}]})
assert '[1]' in h and '✔' in h
p = L.EnginePanel(lambda *a, **k: {}, lambda fn, cb=None: None)
p.load_models([{'provider': 'ollama', 'model': 'qwen3:8b'}, {'provider': 'peer:X', 'model': 'big'}]); assert p.model.count() == 1
assert 'not in this build' in p.show_text({'binary': False})
t = p.show_text({'binary': True, 'ready': True, 'model': 'qwen3:8b', 'mode': 'gpu', 'gpu': {'device': 'RTX', 'layers': 'all', 'usesGpu': True}, 'cache': {'tier': 'nvme', 'files': 2}})
assert 'RTX' in t and 'nvme' in t
assert isinstance(L.media_available(), bool)
src = open(os.path.join(HERE, '..', 'desktop', 'aime_gui.py')).read(); assert 'Version 3.0.0' in src
lp = open(os.path.join(HERE, '..', 'desktop', 'librarypage.py')).read(); assert 'Meaning search' in lp and 'Research' in lp and 'EnginePanel' in lp
print('aime_260_test ok')
