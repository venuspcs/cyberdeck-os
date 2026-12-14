"""AIME 2.6.0 Library viewers: media player, ebook (EPUB) reader, ZIM article reader, research and the llama.cpp
engine panel. All read-only."""
import html, os, posixpath, re, urllib.parse, zipfile
from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QTextBrowser, QSlider, QComboBox,
                             QGroupBox, QLineEdit, QListWidget, QTableWidget, QTableWidgetItem, QMessageBox, QFileDialog, QHeaderView, QCheckBox, QAbstractItemView)

MEDIA_KINDS = ('music', 'video')


def epub_chapters(path, limit=400):
    """Return [(title, xhtml)] in reading order from an EPUB (zip + OPF spine)."""
    out = []
    with zipfile.ZipFile(path) as z:
        cont = z.read('META-INF/container.xml').decode('utf-8', 'replace')
        opf = re.search(r'full-path="([^"]+)"', cont).group(1)
        base = posixpath.dirname(opf)
        o = z.read(opf).decode('utf-8', 'replace')
        items = {m.group(1): m.group(2) for m in re.finditer(r'<item\b[^>]*?id="([^"]+)"[^>]*?href="([^"]+)"', o)}
        items.update({m.group(2): m.group(1) for m in re.finditer(r'<item\b[^>]*?href="([^"]+)"[^>]*?id="([^"]+)"', o)})
        for ref in re.findall(r'<itemref\b[^>]*idref="([^"]+)"', o)[:limit]:
            href = items.get(ref)
            if not href: continue
            full = posixpath.normpath(posixpath.join(base, urllib.parse.unquote(href)))
            try: x = z.read(full).decode('utf-8', 'replace')
            except KeyError: continue
            x = re.sub(r'<img\b[^>]*>', '', x)
            t = re.search(r'<title>(.*?)</title>', x, re.S)
            out.append(((t.group(1).strip() if t else href), x))
    return out


class ReaderDialog(QDialog):
    def __init__(self, parent, title, chapters):
        super().__init__(parent); self.setWindowTitle(title); self.resize(900, 700)
        v = QVBoxLayout(self); self.ch = chapters
        top = QHBoxLayout(); self.pick = QComboBox(); self.pick.addItems([c[0][:80] or f'Part {i+1}' for i, c in enumerate(chapters)]); top.addWidget(self.pick, 1)
        prev = QPushButton('◀'); nxt = QPushButton('▶'); top.addWidget(prev); top.addWidget(nxt); v.addLayout(top)
        self.view = QTextBrowser(); self.view.setOpenExternalLinks(False); v.addWidget(self.view, 1)
        self.pick.currentIndexChanged.connect(self.show_ch); prev.clicked.connect(lambda: self.pick.setCurrentIndex(max(0, self.pick.currentIndex() - 1)))
        nxt.clicked.connect(lambda: self.pick.setCurrentIndex(min(len(self.ch) - 1, self.pick.currentIndex() + 1)))
        if chapters: self.show_ch(0)

    def show_ch(self, i):
        if 0 <= i < len(self.ch): self.view.setHtml(self.ch[i][1])


class ArticleDialog(QDialog):
    def __init__(self, parent, title, body_html):
        super().__init__(parent); self.setWindowTitle(title); self.resize(900, 700)
        v = QVBoxLayout(self); view = QTextBrowser(); view.setHtml(re.sub(r'<img\b[^>]*>', '', body_html or '')); v.addWidget(view)


class ZimWebDialog(QDialog):
    """2.9.7 fallback: the same local ZIM web page inside AIME (Qt WebEngine, JavaScript on) when no host browser could be opened."""
    def __init__(self, parent, url, title=''):
        super().__init__(parent); self.setWindowTitle(title or 'ZIM'); self.resize(1100, 760)
        from PyQt6.QtWebEngineWidgets import QWebEngineView
        v = QVBoxLayout(self); v.setContentsMargins(0, 0, 0, 0); self.view = QWebEngineView(); self.view.setUrl(QUrl(url)); v.addWidget(self.view)


def open_zim_full(parent, http, bg, open_url, file, title='', say=None):
    """2.9.7: double-click a whole ZIM -> AIME starts a local, offline, loopback-only ZIM web server for it and opens that page in the
    user's full default browser (JavaScript and service workers work, so zimit ZIMs render). If no browser opens, a JavaScript-enabled
    in-app view is used; if that is missing too, the plain 2.9.6 reader."""
    say = say or (lambda t: None)
    def plain():
        ZimDialog(parent, http, bg, file, title).exec()
    def done(r, e):
        url = r.get('url') if isinstance(r, dict) else ''
        if e or not url:
            say('Could not start the full ZIM viewer (%s); using the simple reader.' % (e or 'no address')); plain(); return
        ok = False
        try:
            import subprocess
            ok = subprocess.run(['xdg-open', url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15).returncode == 0
        except Exception:
            ok = False
        if ok:
            say('Opened %s in your web browser (%s). It is served from this computer only.' % (title or os.path.basename(file), url)); return
        say('No web browser could be opened; showing it inside AIME instead.')
        try: ZimWebDialog(parent, url, title).exec()
        except Exception: plain()
    say('Starting %s …' % (title or os.path.basename(file)))
    bg(lambda: http('POST', '/api/zim/serve', {'file': file}, timeout=60), done)


class ZimDialog(QDialog):
    """2.9.6: browse one whole ZIM in place. The service reads the header, the home page and single articles from the
    file where it lives (document-portal paths work); nothing is copied, hashed or read in full, so 200 GB ZIMs open as fast as small ones."""
    def __init__(self, parent, http, bg, file, title=''):
        super().__init__(parent); self.http, self.bg, self.file, self.cur = http, bg, file, ''
        self.setWindowTitle(title or os.path.basename(file)); self.resize(1000, 720)
        v = QVBoxLayout(self)
        self.info = QLabel('Opening %s …' % os.path.basename(file)); self.info.setWordWrap(True); v.addWidget(self.info)
        row = QHBoxLayout(); self.q = QLineEdit(); self.q.setPlaceholderText('Search article titles in this ZIM…')
        go = QPushButton('Search'); self.home_btn = QPushButton('Home page'); self.home_btn.setEnabled(False)
        for w in (self.q, go, self.home_btn): row.addWidget(w)
        v.addLayout(row)
        self.results = QListWidget(); self.results.setMaximumHeight(150); self.results.hide(); v.addWidget(self.results)
        self.view = QTextBrowser(); self.view.setOpenLinks(False); self.view.setHtml('<p>Opening…</p>'); v.addWidget(self.view, 1)
        self.home_html = ''; self.hits = []
        go.clicked.connect(self.search); self.q.returnPressed.connect(self.search); self.home_btn.clicked.connect(self.show_home)
        self.results.itemActivated.connect(self.pick); self.results.itemClicked.connect(self.pick)
        self.view.anchorClicked.connect(self.link)
        self.bg(lambda: self.http('GET', '/api/zim/open?' + urllib.parse.urlencode({'file': file}), timeout=60), self.opened)

    @staticmethod
    def _clean(html_text):
        return re.sub(r'<img\b[^>]*>', '', html_text or '')

    def opened(self, r, e):
        if e or not isinstance(r, dict) or r.get('error'):
            self.info.setText('Could not open this ZIM: %s' % (e or (r or {}).get('error') or 'no answer')); self.view.setHtml('<p>Could not open this ZIM.</p>'); return
        size = r.get('size') or 0
        gb = '%.1f GB' % (size / 1e9) if size >= 1e9 else '%.0f MB' % (size / 1e6)
        self.info.setText('%s   |   %s   |   %s entries   |   read in place, not copied' % (r.get('name', ''), gb, format(int(r.get('articles') or 0), ',')))
        self.home_html = self._clean(r.get('mainHtml') or ''); self.cur = r.get('mainPath') or ''
        self.home_btn.setEnabled(bool(self.home_html))
        self.view.setHtml(self.home_html or '<p>This ZIM has no home page. Search for an article title above.</p>')

    def show_home(self):
        if self.home_html: self.view.setHtml(self.home_html)

    def search(self):
        t = self.q.text().strip()
        if not t: return
        self.info.setText('Searching…')
        def got(r, e):
            if e or not isinstance(r, dict): self.info.setText('Search failed: %s' % e); return
            self.hits = r.get('results') or []; self.results.clear()
            for h in self.hits: self.results.addItem(h.get('title') or h.get('path') or '')
            self.results.setVisible(bool(self.hits)); self.info.setText('%d title matches for "%s" (titles are matched from the start)' % (len(self.hits), t))
        self.bg(lambda: self.http('GET', '/api/zim/search?' + urllib.parse.urlencode({'file': self.file, 'q': t}), timeout=60), got)

    def pick(self, item):
        i = self.results.row(item)
        if 0 <= i < len(self.hits): self.load(self.hits[i].get('path', ''))

    def load(self, path):
        if not path: return
        def got(r, e):
            if e or not isinstance(r, dict) or r.get('error'): self.info.setText('Could not open the article: %s' % (e or (r or {}).get('error'))); return
            self.cur = r.get('path') or path; self.view.setHtml(self._clean(r.get('html') or ''))
        self.bg(lambda: self.http('GET', '/api/zim/article?' + urllib.parse.urlencode({'file': self.file, 'path': path}), timeout=60), got)

    def link(self, url):
        href = url.toString()
        if re.match(r'^[a-zA-Z][a-zA-Z0-9+.-]*:', href):
            self.info.setText('External links are not opened from here.'); return
        href = urllib.parse.unquote(href.split('#', 1)[0])
        if not href: return
        path = posixpath.normpath(href.lstrip('/')) if href.startswith('/') else posixpath.normpath(posixpath.join(posixpath.dirname(self.cur), href))
        self.load(path)


def media_available():
    try:
        from PyQt6.QtMultimedia import QMediaPlayer  # noqa: F401
        from PyQt6.QtMultimediaWidgets import QVideoWidget  # noqa: F401
        return True
    except Exception:
        return False


class PlayerDialog(QDialog):
    def __init__(self, parent, path, video):
        from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
        from PyQt6.QtMultimediaWidgets import QVideoWidget
        super().__init__(parent); self.setWindowTitle(os.path.basename(path)); self.resize(900, 600 if video else 160)
        v = QVBoxLayout(self)
        self.player = QMediaPlayer(self); self.audio = QAudioOutput(self); self.player.setAudioOutput(self.audio)
        if video: self.video = QVideoWidget(); v.addWidget(self.video, 1); self.player.setVideoOutput(self.video)
        row = QHBoxLayout(); self.play = QPushButton('Pause'); stop = QPushButton('Stop')
        self.pos = QSlider(Qt.Orientation.Horizontal); self.vol = QSlider(Qt.Orientation.Horizontal); self.vol.setRange(0, 100); self.vol.setValue(80); self.vol.setMaximumWidth(120)
        self.time = QLabel('0:00')
        for w in (self.play, stop, self.pos, self.time, QLabel('Vol'), self.vol): row.addWidget(w)
        v.addLayout(row)
        self.play.clicked.connect(self.toggle); stop.clicked.connect(self.player.stop)
        self.vol.valueChanged.connect(lambda x: self.audio.setVolume(x / 100)); self.audio.setVolume(0.8)
        self.player.durationChanged.connect(lambda d: self.pos.setRange(0, d)); self.player.positionChanged.connect(self.moved)
        self.pos.sliderMoved.connect(self.player.setPosition)
        self.player.setSource(QUrl.fromLocalFile(path)); self.player.play()

    def moved(self, p):
        if not self.pos.isSliderDown(): self.pos.setValue(p)
        self.time.setText('%d:%02d' % (p // 60000, (p // 1000) % 60))

    def toggle(self):
        from PyQt6.QtMultimedia import QMediaPlayer
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState: self.player.pause(); self.play.setText('Play')
        else: self.player.play(); self.play.setText('Pause')

    def closeEvent(self, e):
        self.player.stop(); super().closeEvent(e)


def research_html(r):
    ans = html.escape(r.get('answer') or r.get('error') or 'No answer').replace('\n', '<br>')
    src = ''.join('<li>%s<b>[%d]</b> %s<br><small>%s</small></li>' % ('✔ ' if s.get('cited') else '', s.get('n', 0), html.escape(s.get('title', '')), html.escape(s.get('where', ''))) for s in r.get('sources') or [])
    return '<p>%s</p><h3>Sources</h3><ol style="list-style:none">%s</ol>' % (ans, src or '<li>none found</li>')


class EngineSearchDialog(QDialog):
    """2.8.3: search Hugging Face for GGUF models (the same search as the Models tab), then pick the exact file.
    The download goes to the llama.cpp models folder, so the engine can start it."""
    def __init__(self, parent, http, say, on_done=None):
        super().__init__(parent)
        from local_ai.hfpick import _Back
        self.http, self.say, self.on_done = http, say, on_done; self._back = _Back(self); self.bg = self._back.run; self.rows = []; self._gen = 0
        self.setWindowTitle('Find a GGUF model for the llama.cpp engine'); self.resize(900, 520)
        v = QVBoxLayout(self); row = QHBoxLayout()
        self.q = QLineEdit(); self.q.setPlaceholderText('Search Hugging Face GGUF models, e.g. qwen, llama 3, DavidAU, or a repo like unsloth/Qwen3-8B-GGUF'); self.q.returnPressed.connect(self.search)
        self.go = QPushButton('Search'); self.go.clicked.connect(self.search); self.fit = QCheckBox('Only models that fit this machine'); self.fit.toggled.connect(self.paint)
        for w in (self.q, self.go, self.fit): row.addWidget(w)
        v.addLayout(row)
        self.note = QLabel('Type a name and press Search. Nothing is downloaded until you pick a file and confirm.'); self.note.setWordWrap(True); v.addWidget(self.note)
        self.t = QTableWidget(0, 5); self.t.setHorizontalHeaderLabels(['Model', 'Size', 'Quant', 'License', 'This machine'])
        self.t.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch); self.t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers); self.t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.t.cellDoubleClicked.connect(lambda *_: self.pick()); v.addWidget(self.t, 1)
        b = QHBoxLayout(); self.pk = QPushButton('Pick a file…'); self.pk.clicked.connect(self.pick); b.addWidget(self.pk); b.addStretch(1); cl = QPushButton('Close'); cl.clicked.connect(self.reject); b.addWidget(cl); v.addLayout(b)

    def search(self):
        import urllib.parse
        q = self.q.text().strip()
        if not q: self.note.setText('Type something to search for first.'); return
        self._gen += 1; gen = self._gen; self.go.setEnabled(False); self.note.setText('Searching Hugging Face…')
        self.bg(lambda: self.http('GET', '/api/discover?' + urllib.parse.urlencode({'q': q, 'task': '', 'fit': '0', 'maxgb': '0'}), timeout=40), lambda r, e: self.found(gen, r, e))

    def found(self, gen, r, e):
        if gen != self._gen: return
        self.go.setEnabled(True)
        if e or not isinstance(r, dict): self.note.setText('Search failed: %s' % (e or 'no answer')); return
        self.all = [x for x in (r.get('rows') or []) if x.get('source') == 'huggingface']; self.offline = bool(r.get('offline')); self.paint()

    def paint(self):
        rows = [x for x in getattr(self, 'all', []) if x.get('fit') or not self.fit.isChecked()]; self.rows = rows
        self.t.setRowCount(len(rows))
        for i, x in enumerate(rows):
            vals = [x.get('model') or '', ('%s GB' % x.get('sizeGB')) if x.get('sizeGB') else 'see files', x.get('quant') or '', x.get('license') or '', 'fits' if x.get('fit') else 'too big']
            for j, val in enumerate(vals):
                it = QTableWidgetItem(str(val)); it.setToolTip(str(x.get('why') or val)); self.t.setItem(i, j, it)
        self.note.setText('%d GGUF model%s.%s Select one, then Pick a file.' % (len(rows), '' if len(rows) == 1 else 's', ' Saved list, no connection.' if getattr(self, 'offline', False) else ''))

    def pick(self):
        i = self.t.currentRow()
        if not (0 <= i < len(self.rows)): self.note.setText('Select a model in the list first.'); return
        from local_ai.hfpick import HfPickDialog
        HfPickDialog(self, self.http, None, self.rows[i].get('model') or '', self.say, self.on_done).exec()


class EnginePanel(QGroupBox):
    """llama.cpp engine: start a model Ollama already downloaded, see GPU use, save/restore the prompt cache."""
    def __init__(self, http, bg):
        super().__init__('llama.cpp engine (big and MoE models from fast drives; Ollama stays the default)')
        self.http, self.bg = http, bg
        v = QVBoxLayout(self); row = QHBoxLayout()
        self.model = QComboBox(); self.model.setEditable(True); self.model.setMinimumWidth(240)
        st = QPushButton('Start'); sp = QPushButton('Stop'); sv = QPushButton('Save cache'); rs = QPushButton('Restore cache')
        for w in (self.model, st, sp, sv, rs): row.addWidget(w)
        row.addStretch(1); v.addLayout(row)
        self.state = QLabel('Engine status loads when the service is up.'); self.state.setWordWrap(True); v.addWidget(self.state)
        hf = QHBoxLayout(); self.hf_repo = QLineEdit(); self.hf_repo.setPlaceholderText('Hugging Face repo, e.g. unsloth/Qwen4-35B-A3B-GGUF'); self.hf_file = QLineEdit(); self.hf_file.setPlaceholderText('file.gguf')
        hb = QPushButton('Download GGUF…'); hb.clicked.connect(self.hf_download); pk = QPushButton('Which engine?'); pk.clicked.connect(self.pick)
        sr = QPushButton('Search GGUF models…'); sr.clicked.connect(self.search_models)
        for w in (self.hf_repo, self.hf_file, hb, sr, pk): hf.addWidget(w)
        v.addLayout(hf)
        st.clicked.connect(self.start); sp.clicked.connect(lambda: self.bg(lambda: self.http('POST', '/api/engine/stop', {}, timeout=20), lambda r, e: self.refresh()))
        sv.clicked.connect(lambda: self.cache('save')); rs.clicked.connect(lambda: self.cache('restore'))

    def load_models(self, models):
        names = sorted({m.get('model') for m in models or [] if str(m.get('provider')) == 'ollama' and m.get('model')})
        cur = self.model.currentText(); self.model.clear(); self.model.addItems(names)
        if cur: self.model.setCurrentText(cur)

    def refresh(self):
        self.bg(lambda: self.http('GET', '/api/engine', timeout=10), self.show)

    def show_text(self, r):
        if not isinstance(r, dict): return 'Engine not available.'
        if not r.get('binary'): return 'llama.cpp is not in this build.'
        g = r.get('gpu') or {}; c = r.get('cache') or {}
        s = ('Running ' + str(r.get('model')) + ' (' + str(r.get('mode')) + ')') if r.get('ready') else 'Stopped'
        if r.get('ready') and g.get('usesGpu'): s += '. GPU: %s, layers on GPU: %s' % (g.get('device'), g.get('layers'))
        elif r.get('ready'): s += '. Running on the CPU' + (f" (GPU found: {g.get('device')})" if g.get('device') else '')
        elif g.get('device'): s += '. GPU found: ' + g['device']
        s += '. Cache tier: %s, %s files' % (c.get('tier', '?'), c.get('files', 0))
        return s

    def show(self, r, err=None):
        self.state.setText(f'Engine error: {err}' if err else self.show_text(r))

    def start(self):
        m = self.model.currentText().strip()
        if not m: return
        self.state.setText('Starting ' + m + ' with llama.cpp…')
        self.bg(lambda: self.http('POST', '/api/engine/start', self.start_target(m), timeout=180), lambda r, e: self.show(None, e) if e else self.refresh())

    def pick(self):
        m = self.model.currentText().strip()
        import urllib.parse
        self.bg(lambda: self.http('GET', '/api/engine/pick?' + urllib.parse.urlencode({'model': m}), timeout=20), lambda r, e: self.state.setText(f'Engine pick failed: {e}' if e else f"{m}: use {r.get('engine')} ({r.get('why')})"))

    def hf_download(self):
        repo, f = self.hf_repo.text().strip(), self.hf_file.text().strip()
        if not repo or not f: self.state.setText('Type the Hugging Face repo and the .gguf file name first.'); return
        if QMessageBox.question(self, 'Download model', f'Download {f} from huggingface.co/{repo}? Big models take a lot of disk space.') != QMessageBox.StandardButton.Yes: return
        self.state.setText('Downloading ' + f + ' …')
        self.bg(lambda: self.http('POST', '/api/engine/hf', {'repo': repo, 'file': f, 'consent': True}, timeout=7200),
                lambda r, e: self.state.setText(f'Download failed: {e}' if e else f"Downloaded {r.get('got', 0) // 1048576} MB. Start it by typing gguf:{os.path.basename(r.get('dest', ''))} as the model."))

    def search_models(self):
        EngineSearchDialog(self, self.http, self.state.setText, self.downloaded).exec()

    def downloaded(self, r):
        """2.8.3: a model downloaded from the search shows up in the model box, ready to Start."""
        name = 'gguf:' + os.path.basename((r or {}).get('dest', ''))
        if name != 'gguf:' and self.model.findText(name) < 0: self.model.addItem(name)
        if name != 'gguf:': self.model.setCurrentText(name); self.state.setText('Downloaded. %s is ready: press Start.' % name)

    def start_target(self, m):
        return {'gguf': m[5:]} if m.startswith('gguf:') else {'model': m}

    def cache(self, action):
        self.bg(lambda: self.http('POST', '/api/engine/cache', {'action': action, 'name': 'chat'}, timeout=130), lambda r, e: self.state.setText(f'Cache {action}: ' + (str(e) if e else 'done')))


class PdfDialog(QDialog):
    """2.7.0: built-in PDF reader (Qt PDF)."""
    def __init__(self, parent, path):
        from PyQt6.QtPdf import QPdfDocument
        from PyQt6.QtPdfWidgets import QPdfView
        super().__init__(parent); self.setWindowTitle(os.path.basename(path)); self.resize(900, 900)
        v = QVBoxLayout(self); self.doc = QPdfDocument(self); self.doc.load(path)
        self.view = QPdfView(self); self.view.setDocument(self.doc); self.view.setPageMode(QPdfView.PageMode.MultiPage); v.addWidget(self.view)


def pdf_available():
    try:
        from PyQt6.QtPdf import QPdfDocument  # noqa: F401
        from PyQt6.QtPdfWidgets import QPdfView  # noqa: F401
        return True
    except Exception:
        return False


def human(n):
    n = float(n or 0)
    for u in ('B', 'KB', 'MB', 'GB'):
        if n < 1024: return '%.0f %s' % (n, u)
        n /= 1024
    return '%.1f TB' % n


class NomadDialog(QDialog):
    """2.7.0: Nomad downloads. Search the Kiwix catalog and download a ZIM into the AIME Library folder."""
    def __init__(self, parent, http, bg):
        super().__init__(parent); self.http, self.bg = http, bg; self.setWindowTitle('Get offline libraries (Kiwix ZIMs)'); self.resize(900, 600)
        v = QVBoxLayout(self); row = QHBoxLayout(); self.q = QLineEdit(); self.q.setPlaceholderText('e.g. medicine, wikipedia, gutenberg'); go = QPushButton('Search'); row.addWidget(self.q); row.addWidget(go); v.addLayout(row)
        self.t = QTableWidget(0, 4); self.t.setHorizontalHeaderLabels(['Title', 'Size', 'Articles', 'Name']); self.t.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch); v.addWidget(self.t, 1)
        b = QHBoxLayout(); dl = QPushButton('Download selected…'); self.info = QLabel(''); self.info.setWordWrap(True); b.addWidget(dl); b.addWidget(self.info, 1); v.addLayout(b)
        go.clicked.connect(self.search); self.q.returnPressed.connect(self.search); dl.clicked.connect(self.download); self.rows = []
        x = QHBoxLayout(); eb = QPushButton('Search free ebooks (Project Gutenberg)'); eb.clicked.connect(self.ebooks); up = QPushButton('Check for newer ZIMs (Update all)'); up.clicked.connect(self.updates); x.addWidget(eb); x.addWidget(up); x.addStretch(1); v.addLayout(x); self.mode = 'zim'

    def search(self):
        import urllib.parse
        q = self.q.text().strip(); self.info.setText('Searching the Kiwix catalog…')
        self.bg(lambda: self.http('GET', '/api/nomad/catalog?' + urllib.parse.urlencode({'q': q}), timeout=30), self.show_rows)

    def show_rows(self, r, e):
        if e: self.info.setText(f'Catalog not reachable: {e}'); return
        self.rows = r.get('results') or []; self.dir = r.get('dir', ''); self.t.setRowCount(len(self.rows))
        for i, x in enumerate(self.rows):
            for j, val in enumerate([x.get('title'), human(x.get('sizeBytes')), x.get('articles'), x.get('name')]): self.t.setItem(i, j, QTableWidgetItem(str(val)))
        self.info.setText(f'{len(self.rows)} found. Downloads go to {self.dir}')

    def ebooks(self):
        import urllib.parse
        q = self.q.text().strip(); self.info.setText('Searching Project Gutenberg…')
        def done(r, e):
            if e: self.info.setText('Ebook search failed: %s' % e); return
            self.mode = 'ebook'; self.rows = r.get('results') or []; self.dir = r.get('dir', ''); self.t.setRowCount(len(self.rows))
            for i, x in enumerate(self.rows):
                for j, val in enumerate([x.get('title'), 'EPUB', x.get('authors'), x.get('id')]): self.t.setItem(i, j, QTableWidgetItem(str(val)))
            self.info.setText('%d ebooks. They go to %s/Ebooks' % (len(self.rows), self.dir))
        self.bg(lambda: self.http('GET', '/api/ebooks/search?' + urllib.parse.urlencode({'q': q}), timeout=30), done)

    def updates(self):
        self.info.setText('Checking the Kiwix catalog for newer versions of your ZIMs…')
        def done(r, e):
            if e: self.info.setText('Update check failed: %s' % e); return
            ups = r.get('updates') or []; self.mode = 'zim'; self.rows = [{'title': os.path.basename(u['file']) + ' -> ' + u['newer'], 'sizeBytes': u.get('sizeBytes'), 'articles': '', 'name': u['have'], 'url': u['url']} for u in ups]
            self.t.setRowCount(len(self.rows))
            for i, x in enumerate(self.rows):
                for j, val in enumerate([x['title'], human(x.get('sizeBytes')), '', 'have ' + x['name']]): self.t.setItem(i, j, QTableWidgetItem(str(val)))
            self.info.setText('Checked %s ZIMs: %d have a newer version. Select one and press Download (your old file stays until you delete it).' % (r.get('checked', 0), len(ups)))
        self.bg(lambda: self.http('GET', '/api/nomad/updates', timeout=300), done)

    def download(self):
        i = self.t.currentRow()
        if getattr(self, 'mode', 'zim') == 'ebook' and 0 <= i < len(self.rows):
            x = self.rows[i]
            if QMessageBox.question(self, 'Download', 'Download the ebook "%s"?' % x.get('title')) != QMessageBox.StandardButton.Yes: return
            self.bg(lambda: self.http('POST', '/api/ebooks/download', {'url': x.get('url'), 'title': x.get('title'), 'consent': True}, timeout=120), lambda r, e: self.info.setText('Download failed: %s' % e if e else 'Saved %s and added it to the Library.' % r.get('file')))
            return
        if not (0 <= i < len(self.rows)): return
        x = self.rows[i]
        if QMessageBox.question(self, 'Download', f"Download {x.get('title')} ({human(x.get('sizeBytes'))}) to {self.dir}?") != QMessageBox.StandardButton.Yes: return
        self.bg(lambda: self.http('POST', '/api/nomad/download', {'url': x.get('url'), 'consent': True}, timeout=30), lambda r, e: self.info.setText(f'Download failed: {e}' if e else 'Downloading in the background; it is added to the Library when done.'))
