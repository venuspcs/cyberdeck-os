"""AIME 2.5.0: Library tab. Offline library (Project Nomad's music, video, ebooks, ZIMs, notes and maps) and
fast-drive info. Read-only: opening an item hands it to the desktop's default app."""
import os, threading, urllib.parse
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (QMessageBox, QCheckBox, QDialog, QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QComboBox, QPushButton, QLabel,
                             QTableWidget, QTableWidgetItem, QHeaderView, QFileDialog, QGroupBox, QAbstractItemView, QPlainTextEdit)
from sectionresize import VerticalSection, scroll_vertical

KIND_LABELS = [('', 'Everything'), ('music', 'Music'), ('video', 'Video'), ('ebook', 'Ebooks'), ('zim', 'ZIM libraries'), ('kb', 'Notes and documents'), ('map', 'Maps')]


def human_size(n):
    n = float(n or 0)
    for unit in ('B', 'KB', 'MB', 'GB', 'TB'):
        if n < 1024 or unit == 'TB':
            return f'{n:.0f} {unit}' if unit in ('B', 'KB') else f'{n:.1f} {unit}'
        n /= 1024


def library_query(q, kind=''):
    return '/api/library?' + urllib.parse.urlencode({'q': q, 'kind': kind})


class LibraryPage(QWidget):
    def __init__(self, app, http, bg, open_external):
        super().__init__()
        self.app, self.http, self.bg, self.open_external = app, http, bg, open_external
        body = QWidget(); v = QVBoxLayout(body); outer = QVBoxLayout(self); outer.setContentsMargins(0, 0, 0, 0); outer.addWidget(scroll_vertical(body))   # 2.8.3: the page scrolls, the results box has a drag grip like the other tabs
        head = QLabel('<b>Offline Library</b>: your music, videos, ebooks, ZIM libraries (Kiwix), notes and maps, '
                      'including Project Nomad\'s library. Ask AIME about it in Home too, for example "/library first aid".')
        head.setWordWrap(True); v.addWidget(head)
        row = QHBoxLayout()
        self.q = QLineEdit(); self.q.setPlaceholderText('Search the offline library'); self.q.returnPressed.connect(self.search)
        self.kind = QComboBox()
        for key, label in KIND_LABELS: self.kind.addItem(label, key)
        go = QPushButton('Search'); go.clicked.connect(self.search)
        rescan = QPushButton('Rescan'); rescan.clicked.connect(self.rescan)
        add = QPushButton('Add folder…'); add.clicked.connect(self.add_folder)
        self.meaning = QCheckBox('Meaning search'); self.meaning.setToolTip('Find things by meaning, not just the words (needs the small all-minilm model)')
        build = QPushButton('Build meaning index'); build.clicked.connect(self.build_meaning)
        ask = QPushButton('Research…'); ask.clicked.connect(self.research)
        getz = QPushButton('Get libraries…'); getz.clicked.connect(self.get_libraries)
        for w in (self.q, self.kind, go, self.meaning, rescan, add, build, ask, getz): row.addWidget(w)
        v.addLayout(row)
        self.info = QLabel('Library index loads when the service is up.'); self.info.setWordWrap(True); v.addWidget(self.info)
        self.table = QTableWidget(0, 4); self.table.setHorizontalHeaderLabels(['Kind', 'Title', 'Size', 'Where'])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.cellDoubleClicked.connect(self.open_row)
        self.table_section = VerticalSection('library.results', self.table, 320, label='Library results'); v.addWidget(self.table_section)
        tip = QLabel('Double-click an item to open it in its usual app.'); v.addWidget(tip)
        fast = QGroupBox('Fast drives for big models (NVMe, SSD, Intel Optane)')
        fv = QVBoxLayout(fast)
        self.drives = QLabel('Drive check loads when the service is up.'); self.drives.setWordWrap(True); fv.addWidget(self.drives)
        b = QHBoxLayout(); r = QPushButton('Check drives'); r.clicked.connect(self.load_drives); c = QPushButton('Clear chat cache'); c.clicked.connect(self.clear_cache)
        o = QPushButton('Pick Optane folder…'); o.clicked.connect(self.pick_optane)
        b.addWidget(r); b.addWidget(c); b.addWidget(o); b.addStretch(1); fv.addLayout(b)
        self.drive_btn = r; self._checking = False; self._tick_n = 0
        self.drive_log = QPlainTextEdit(); self.drive_log.setReadOnly(True); self.drive_log.setMaximumHeight(130); self.drive_log.setPlaceholderText('Drive check log: press Check drives.'); fv.addWidget(self.drive_log)
        self.drive_timer = QTimer(self); self.drive_timer.timeout.connect(self.drive_tick)
        v.addWidget(fast)
        import library26 as L26
        self.engine = L26.EnginePanel(self.http, self.bg); v.addWidget(self.engine)
        self.rows = []

    def showEvent(self, e):
        super().showEvent(e)
        if not self.rows: self.search(); self.load_drives()
        self.engine.refresh(); self.bg(lambda: self.http('GET', '/api/models', timeout=10), lambda r, e: None if e else self.engine.load_models(r))

    def search(self):
        q, kind = self.q.text().strip(), self.kind.currentData() or ''
        meaning = self.meaning.isChecked() and q
        def work():
            r = self.http('GET', library_query(q, kind), timeout=15)
            if meaning:
                m = self.http('GET', '/api/library/meaning?' + urllib.parse.urlencode({'q': q, 'kind': kind}), timeout=60)
                r['results'] = m.get('results') or []; r['mode'] = m.get('mode')
            if q and kind in ('', 'zim'):
                z = self.http('GET', '/api/zim/search?' + urllib.parse.urlencode({'q': q}), timeout=30)
                r['zimlocal'] = z.get('results') or []
            return r
        self.bg(work, self.show_results)

    def show_results(self, r, err):
        if err or not isinstance(r, dict):
            self.info.setText(f'Library not available: {err}'); return
        counts = r.get('counts') or {}
        parts = [f"{counts.get(k, 0)} {label.lower()}" for k, label in KIND_LABELS[1:] if counts.get(k)]
        roots = ', '.join(r.get('roots') or []) or 'none found'
        state = 'scanning…' if r.get('scanning') else (f"{r.get('total', 0)} items" + (f" ({', '.join(parts)})" if parts else ''))
        self.info.setText(f'{state}. Folders: {roots}')
        self.rows = list(r.get('results') or [])
        for z in r.get('zimlocal') or []:
            self.rows.append({'k': 'zim article', 't': z.get('title', ''), 's': 0, 'p': z.get('file', '') + '#' + z.get('path', ''), 'zf': z.get('file'), 'zp': z.get('path')})
        if not r.get('zimlocal'):
            for z in r.get('zim') or []:
                self.rows.append({'k': 'article', 't': z.get('title', ''), 's': 0, 'p': z.get('link', '')})
        if r.get('mode') == 'keyword' and self.meaning.isChecked(): self.info.setText(self.info.text() + '  (meaning index not built yet: keyword results)')
        self.table.setRowCount(len(self.rows))
        for i, it in enumerate(self.rows):
            vals = [it.get('k', ''), it.get('t', ''), human_size(it.get('s')) if it.get('s') else '', it.get('p', '')]
            for j, val in enumerate(vals): self.table.setItem(i, j, QTableWidgetItem(str(val)))

    def open_row(self, row, _col):
        if not (0 <= row < len(self.rows)): return
        it = self.rows[row]; p = it.get('p', ''); k = it.get('k')
        import library26 as L26
        try:
            if it.get('zf'):
                def got(r, e):
                    if e or not isinstance(r, dict): self.info.setText(f'Could not open the article: {e}'); return
                    L26.ArticleDialog(self, r.get('title', ''), r.get('html', '')).exec()
                self.bg(lambda: self.http('GET', '/api/zim/article?' + urllib.parse.urlencode({'file': it['zf'], 'path': it['zp']}), timeout=30), got); return
            if k == 'zim' and p and not p.startswith('http'):   # 2.9.7: a whole ZIM opens in the full web browser from a local offline server (2.9.6 reader is the fallback)
                L26.open_zim_full(self, self.http, self.bg, self.open_external, p, it.get('t', ''), self.info.setText); return
            if k in L26.MEDIA_KINDS and L26.media_available():
                L26.PlayerDialog(self, p, k == 'video').exec(); return
            if p.lower().endswith('.pdf') and L26.pdf_available():
                L26.PdfDialog(self, p).exec(); return
            if k == 'ebook' and p.lower().endswith(('.mobi', '.azw3', '.azw')):   # 2.8.0: MOBI/AZW3 reader
                self.bg(lambda: self.http('GET', '/api/library/book?' + __import__('urllib.parse').parse.urlencode({'file': p}), timeout=60), lambda r, e: QMessageBox.information(self, 'AIME', 'Could not open it: %s' % e) if e else L26.ArticleDialog(self, r.get('title') or os.path.basename(p), r.get('html', '')).exec()); return
            if k == 'ebook' and p.lower().endswith('.epub'):
                L26.ReaderDialog(self, it.get('t', ''), L26.epub_chapters(p)).exec(); return
        except Exception as e:
            self.info.setText(f'Built-in viewer failed ({e}); opening it in the usual app.')
        self.open_external(p if p.startswith('http') else 'file://' + urllib.parse.quote(p))

    def get_libraries(self):
        import library26 as L26
        L26.NomadDialog(self, self.http, self.bg).exec()

    def pick_optane(self):
        d = QFileDialog.getExistingDirectory(self, 'Pick a folder on your Intel Optane drive (AIME keeps its caches there)')
        if d: self.bg(lambda: self.http('POST', '/api/storage/optane', {'dir': d}), lambda r, e: self.drives.setText(f'Optane folder: {e}' if e else f"Cache tier: {r.get('tier')} at {r.get('dir')}"))

    def build_meaning(self):
        self.info.setText('Building the meaning index (first time can take a few minutes)…')
        self.bg(lambda: self.http('POST', '/api/library/embed', {}, timeout=1800), lambda r, e: self.info.setText(f'Meaning index: {e}' if e else f"Meaning index ready: {r.get('rows')} items ({r.get('model')})"))

    def research(self):
        q = self.q.text().strip()
        if not q: self.info.setText('Type a question in the search box, then press Research.'); return
        self.info.setText('Researching: ' + q + ' …')
        import library26 as L26
        def done(r, e):
            if e: self.info.setText(f'Research failed: {e}'); return
            d = QDialog(self); d.setWindowTitle('Research: ' + q); d.resize(900, 700); lay = QVBoxLayout(d)
            from PyQt6.QtWidgets import QTextBrowser
            b = QTextBrowser(); b.setHtml(L26.research_html(r)); lay.addWidget(b); self.info.setText('Research done.'); d.exec()
        self.bg(lambda: self.http('POST', '/api/research', {'question': q}, timeout=900), done)

    def rescan(self):
        self.info.setText('Scanning the library…')
        self.bg(lambda: self.http('POST', '/api/library/scan', {}, timeout=600), lambda r, e: self.search())

    def add_folder(self):
        d = QFileDialog.getExistingDirectory(self, 'Add a library folder')
        if d: self.bg(lambda: self.http('POST', '/api/library/roots', {'add': d}), lambda r, e: self.rescan())

    def log_drive(self, text):
        self.drive_log.appendPlainText(text)

    def drive_tick(self):
        self._tick_n += 1
        self.drives.setText('Checking drives… %d s' % self._tick_n)
        if self._tick_n in (5, 10, 20): self.log_drive('Still checking (%d s)…' % self._tick_n)

    def load_drives(self):
        '''2.8.3: shows "Checking…" while it runs, writes each step to the log, and ends with a clear result or error.'''
        if self._checking: return
        self._checking = True; self._tick_n = 0; self.drive_btn.setEnabled(False)
        self.drive_log.clear(); self.log_drive('Checking drives…'); self.log_drive('Reading the drive list and the chat cache from the AIME service')
        self.drives.setText('Checking drives…'); self.drive_timer.start(1000)
        self.bg(lambda: self.http('GET', '/api/storage', timeout=25), self.show_drives)

    def show_drives(self, r, err):
        self.drive_timer.stop(); self._checking = False; self.drive_btn.setEnabled(True)
        if err or not isinstance(r, dict):
            self.drives.setText(f'Drive check failed: {err or "no answer from the AIME service"}'); self.log_drive(f'FAILED: {err or "no answer from the AIME service"}'); return
        for d in r.get('drives') or []:
            self.log_drive('Found %s %s (%s GB%s)' % (d.get('kind', '').upper(), d.get('model') or d.get('name'), d.get('sizeGB'), ', removable' if d.get('removable') else ''))
        for p in (r.get('history') or {}).get('parts') or []: self.log_drive('%s: %d files, %s' % (p.get('name'), p.get('files', 0), human_size(p.get('bytes', 0))))
        if r.get('modelsOn'): self.log_drive('Models are on the %s drive %s' % (r['modelsOn'].get('kind', ''), r['modelsOn'].get('name', '')))
        if r.get('advice'): self.log_drive(r['advice'])
        self.log_drive('Done: %d drive%s checked.' % (len(r.get('drives') or []), '' if len(r.get('drives') or []) == 1 else 's'))
        lines = [f"{d.get('kind', '').upper()}  {d.get('model') or d.get('name')}  {d.get('sizeGB')} GB" for d in r.get('drives') or []]
        cache = r.get('cache') or {}
        txt = '\n'.join(lines) or 'No drives found.'
        if r.get('advice'): txt += '\n' + r['advice']
        hist = r.get('history') or {}
        txt += f"\nChat history, memory and jobs: {hist.get('files', 0)} files, {human_size(hist.get('bytes', 0))}"
        txt += f"\nEngine chat cache (only the llama.cpp engine fills it): {cache.get('files', 0)} files, {human_size(cache.get('bytes', 0))}"
        self.drives.setText(txt)

    def clear_cache(self):
        self.bg(lambda: self.http('POST', '/api/cache/clear', {}), lambda r, e: self.load_drives())
