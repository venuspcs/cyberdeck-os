import urllib.parse
"""AIME 2.8.5 Extras (Hardware tab): add-ons downloaded in the app, security check of your own gear,
ZIM full-text search, offline maps, local images, and a browser agent that asks before each step.
Nothing large is bundled: tools, engines, models and maps are downloaded here into the save folder picked on first run."""
import json
from PyQt6.QtCore import QTimer, Qt, QUrl
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QLabel, QPushButton, QLineEdit, QCheckBox, QComboBox,
                             QTableWidget, QTableWidgetItem, QMessageBox, QPlainTextEdit, QTextBrowser, QDialog, QAbstractItemView, QHeaderView)
from botspage import RunView


def fmt_bytes(n):
    n = n or 0
    return '%.2f GB' % (n / 1e9) if n >= 1e9 else '%.1f MB' % (n / 1e6) if n >= 1e6 else '%d KB' % (n // 1000) if n else '?'


def addon_status(a):
    j = a.get('job') or {}
    if a.get('unavailable'): return 'Not for this computer: ' + a['unavailable']
    if j and j.get('queued') and not j.get('error'): return 'Waiting in line…'   # 2.8.5 fix1
    if j and not j.get('done') and not j.get('error'):
        t = j.get('total') or 0; g = j.get('got') or 0
        return 'Downloading %s%s' % (fmt_bytes(g), (' of %s (%d%%)' % (fmt_bytes(t), 100 * g // t)) if t else '')
    if j and j.get('error'): return ('Cancelled' if j['error'] == 'cancelled' else 'Failed: ' + j['error'])
    return 'Installed' if a.get('installed') else 'Not downloaded'


def security_text(r):
    if r.get('cancelled'): return r.get('answer', 'Cancelled.')
    if r.get('error'): return 'Failed: ' + r['error']
    icon = {'ok': '✅', 'info': 'ℹ️', 'warn': '⚠️', 'bad': '❌'}
    s = '**Checked:** %s. Firewall: %s.\n\n' % (r.get('scope', ''), r.get('firewall', 'unknown'))
    s += '\n'.join('- %s %s' % (icon.get(f.get('level'), '•'), f.get('text', '')) for f in r.get('findings') or [])
    ls = r.get('listening') or []
    if ls: s += '\n\n**Open ports on this computer:** ' + ', '.join(sorted({'%s/%s%s' % (l['port'], l['proto'], ' (everyone)' if l.get('everyone') else '') for l in ls}))
    if r.get('lan'): s += '\n\n**Devices on your network:**\n' + '\n'.join('- %s: %s' % (h['host'], ', '.join(str(p) for p in h['open'])) for h in r['lan'])
    if r.get('log'): s += '\n\n_Saved to %s_' % r['log']
    return s


class ExtrasBox(QGroupBox):
    def __init__(self, main):
        super().__init__('Extras: add-ons, security check, ZIM full-text, maps, images, browser'); self.main = main; v = QVBoxLayout(self)
        note = QLabel('Big pieces are never bundled. Download each add-on here when you want it; the size is shown first, you can cancel, and AIME warns when it will not fit. Files go in the folder you picked on first run.'); note.setWordWrap(True); v.addWidget(note)
        self.table = QTableWidget(0, 3); self.table.setHorizontalHeaderLabels(['Add-on', 'Size', 'Status']); self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows); self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection); self.table.setToolTip('Click one add-on, or Ctrl/Shift-click to pick several, then press Download.'); self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch); self.table.setMinimumHeight(170); v.addWidget(self.table)
        row = QHBoxLayout(); self.b_dl = QPushButton('Download'); self.b_cx = QPushButton('Cancel download'); self.b_rm = QPushButton('Remove'); self.folder = QLabel(''); self.folder.setWordWrap(True)
        for b in (self.b_dl, self.b_cx, self.b_rm): row.addWidget(b)
        row.addWidget(self.folder, 1); v.addLayout(row)
        self.b_dl.clicked.connect(lambda: self.download(False)); self.b_cx.clicked.connect(self.cancel); self.b_rm.clicked.connect(self.remove)
        self.addons = []; self.timer = QTimer(self); self.timer.timeout.connect(lambda: self.refresh(False))
        # security
        g = QGroupBox('Security check (your own computer and home network only)'); gv = QVBoxLayout(g)
        w = QLabel('Looks for open ports, a firewall that is off and weak SSH settings on this computer. The network scan only covers your own home/office network (10.x, 172.16-31.x, 192.168.x). Only scan gear you own.'); w.setWordWrap(True); gv.addWidget(w)
        r2 = QHBoxLayout(); self.sec_lan = QCheckBox('Also scan my local network'); r2.addWidget(self.sec_lan); r2.addStretch(1); b = QPushButton('Run security check'); b.clicked.connect(self.security); r2.addWidget(b); gv.addLayout(r2)
        self.sec_out = QTextBrowser(); self.sec_out.setMaximumHeight(260); self.sec_out.hide(); self.sec_view = RunView(main, self.sec_out); gv.addWidget(self.sec_view); gv.addWidget(self.sec_out)
        rw = QHBoxLayout(); self.weekly = QCheckBox('Weekly security check (runs on its own, flags new devices and new open ports)'); self.weekly.clicked.connect(self.weekly_toggle); rw.addWidget(self.weekly)
        wb = QPushButton('Run weekly check now'); wb.clicked.connect(self.weekly_now); rw.addWidget(wb); rw.addStretch(1); gv.addLayout(rw)
        self.weekly_lbl = QLabel(''); self.weekly_lbl.setWordWrap(True); gv.addWidget(self.weekly_lbl); v.addWidget(g)
        if hasattr(main, 'run_bg_http'): QTimer.singleShot(1500, self.weekly_refresh)
        # zim full-text
        g = QGroupBox('ZIM search (Search inside zims needs the ZIM full-text search tool)'); gv = QVBoxLayout(g); r3 = QHBoxLayout(); self.zq = QLineEdit(); self.zq.setPlaceholderText('Words to find in ZIM titles, or inside the articles'); r3.addWidget(self.zq, 1)
        b = QPushButton('Search'); b.setToolTip('Quick search of ZIM titles and names'); b.clicked.connect(self.zim_titles); r3.addWidget(b)
        b2 = QPushButton('Search inside zims'); b2.setToolTip('Full-text search (Xapian) inside the ZIM articles'); b2.clicked.connect(self.zim_search); r3.addWidget(b2)
        self.z_cancel = QPushButton('Cancel'); self.z_cancel.setEnabled(False); self.z_cancel.clicked.connect(self.zim_cancel); r3.addWidget(self.z_cancel)
        gv.addLayout(r3); self.z_status = QLabel(''); self.z_status.setWordWrap(True); gv.addWidget(self.z_status)
        self.zout = QPlainTextEdit(); self.zout.setReadOnly(True); self.zout.setMaximumHeight(160); self.zout.hide(); gv.addWidget(self.zout); self.zq.returnPressed.connect(self.zim_search)
        self.z_rid = ''; self.z_t0 = 0.0; self.z_step = ''; self.z_timer = QTimer(self); self.z_timer.timeout.connect(self.z_tick); v.addWidget(g)
        # maps
        g = QGroupBox('Offline maps (needs the map cutter and map viewer add-ons)'); gv = QVBoxLayout(g); r4 = QHBoxLayout(); self.region = QComboBox(); r4.addWidget(self.region, 1)
        b1 = QPushButton('Check size'); b1.clicked.connect(lambda: self.map_get(True)); b2 = QPushButton('Download map'); b2.clicked.connect(lambda: self.map_get(False)); r4.addWidget(b1); r4.addWidget(b2); gv.addLayout(r4)
        self.map_out = QPlainTextEdit(); self.map_out.setReadOnly(True); self.map_out.setMaximumHeight(110); self.map_out.hide(); self.map_view = RunView(main, self.map_out); gv.addWidget(self.map_view); gv.addWidget(self.map_out)
        r5 = QHBoxLayout(); self.maps = QComboBox(); r5.addWidget(self.maps, 1); b3 = QPushButton('Open map'); b3.clicked.connect(self.open_map); r5.addWidget(b3); gv.addLayout(r5); v.addWidget(g); self.port = 0
        # images
        g = QGroupBox('Make an image (needs the image engine and image model add-ons)'); gv = QVBoxLayout(g); r6 = QHBoxLayout(); self.iprompt = QLineEdit(); self.iprompt.setPlaceholderText('Describe the picture, e.g. a red barn in snow at sunrise'); r6.addWidget(self.iprompt, 1)
        b = QPushButton('Make image'); b.clicked.connect(self.make_image); r6.addWidget(b); gv.addLayout(r6); self.iout = QPlainTextEdit(); self.iout.setReadOnly(True); self.image_group = g   # 2.8.7: hidden on ARM
        self.iout.setMaximumHeight(70); self.iout.hide(); self.iview = RunView(main, self.iout); gv.addWidget(self.iview); gv.addWidget(self.iout)
        self.ipic = QLabel(''); self.ipic.setAlignment(Qt.AlignmentFlag.AlignCenter); gv.addWidget(self.ipic); v.addWidget(g)
        # browser
        g = QGroupBox('Browser agent (asks before each step)'); gv = QVBoxLayout(g); r7 = QHBoxLayout(); self.bgoal = QLineEdit(); self.bgoal.setPlaceholderText('What should AIME do on the web? e.g. find the NOAA forecast for Robertsdale, AL'); r7.addWidget(self.bgoal, 1)
        b = QPushButton('Start browser'); b.clicked.connect(self.browser); r7.addWidget(b); gv.addLayout(r7)
        w = QLabel('AIME shows each step (open, click, type) and waits for you. It never types passwords or card numbers.'); w.setWordWrap(True); gv.addWidget(w); v.addWidget(g)
        if hasattr(main, 'run_bg_http'): QTimer.singleShot(1200, lambda: (self.refresh(True), self.load_maps()))

    # ---- add-ons
    def refresh(self, sizes=False):
        self.main.run_bg_http('GET', '/api/addons' + ('' if sizes else '?sizes=0'), None, 60, self.show_addons)

    def show_addons(self, r, e):
        if e or not isinstance(r, dict): self.folder.setText('Could not list add-ons: %s' % e); return
        old = {a['id']: a for a in self.addons}; self.addons = r.get('addons') or []
        if r.get('images') is False and hasattr(self, 'image_group'): self.image_group.hide()   # 2.8.7: no image making on ARM
        for a in self.addons:
            if not a.get('size') and old.get(a['id'], {}).get('size'): a['size'] = old[a['id']]['size']
        sel = self.table.currentRow(); chosen = set(self.selected_rows()); self.table.setRowCount(len(self.addons))
        for i, a in enumerate(self.addons):
            for c, t in enumerate((a['name'], fmt_bytes(a.get('size')), addon_status(a))): self.table.setItem(i, c, QTableWidgetItem(t))
        if chosen:   # keep a multi-selection across the live progress refresh
            sm = self.table.selectionModel(); from PyQt6.QtCore import QItemSelectionModel
            for i in sorted(chosen):
                if i < len(self.addons): sm.select(self.table.model().index(i, 0), QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows)
            if 0 <= sel < len(self.addons): sm.setCurrentIndex(self.table.model().index(sel, 0), QItemSelectionModel.SelectionFlag.NoUpdate)
        elif 0 <= sel < len(self.addons): self.table.selectRow(sel)
        self.folder.setText(('Saving to %s (%s free)' % (r.get('folder'), fmt_bytes(r.get('free')))) if r.get('folder') else 'Pick where AIME saves files first (asked on first run).')
        busy = any((a.get('job') or {}) and not a['job'].get('done') and not a['job'].get('error') for a in self.addons)
        if busy and not self.timer.isActive(): self.timer.start(1500)
        if not busy and self.timer.isActive(): self.timer.stop(); self.load_maps()

    def selected_rows(self):
        return sorted({i.row() for i in self.table.selectionModel().selectedRows()}) if self.table.selectionModel() else []

    def current(self):
        rows = self.selected_rows()
        if len(rows) == 1 and rows[0] < len(self.addons): return self.addons[rows[0]]
        i = self.table.currentRow()
        return self.addons[i] if not rows and 0 <= i < len(self.addons) and self.table.item(i, 0) and self.table.item(i, 0).isSelected() else None

    def selected(self):
        return [self.addons[i] for i in self.selected_rows() if i < len(self.addons)]

    def download(self, force, ids=None):
        pick = self.selected()
        if ids is not None: pick = [a for a in self.addons if a['id'] in ids]
        pick = [a for a in pick if not a.get('unavailable')]
        if not pick: QMessageBox.information(self, 'AIME', 'Pick one or more add-ons in the list first (Ctrl-click or Shift-click to pick several).'); return
        if len(pick) > 1: return self.download_many(pick, force)
        a = pick[0]
        if not force and QMessageBox.question(self, 'AIME', 'Download %s (%s)?' % (a['name'], fmt_bytes(a.get('size')))) != QMessageBox.StandardButton.Yes: return
        def done(r, e):
            if e: QMessageBox.warning(self, 'AIME', 'Could not start: %s' % e); return
            err = (r or {}).get('error') or ''
            if err.startswith('too big') and not force:
                m = QMessageBox(QMessageBox.Icon.Warning, 'AIME', '%s\n\nDownload anyway?' % err, QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, self); m.setDefaultButton(QMessageBox.StandardButton.No)
                if m.exec() == QMessageBox.StandardButton.Yes: self.download(True, [a['id']])
                return
            if err: QMessageBox.warning(self, 'AIME', err)
            self.refresh(False); self.timer.start(1500)
        self.main.run_bg_http('POST', '/api/addons/download', {'id': a['id'], 'force': bool(force)}, 60, done)

    def download_many(self, pick, force):
        """2.8.5 fix1: several add-ons at once. Shows the total size, checks the total against free space, then queues them one after another."""
        ids = [a['id'] for a in pick]
        def planned(plan, e):
            if e or not isinstance(plan, dict): QMessageBox.warning(self, 'AIME', 'Could not check the sizes: %s' % e); return
            items = plan.get('items') or []
            lines = '\n'.join('• %s (%s)' % (x['name'], fmt_bytes(x.get('size'))) for x in items if not x.get('unavailable'))
            total = plan.get('total') or 0
            if not force:
                msg = 'Download %d add-ons, one after another?\n\n%s\n\nTotal: %s (%s free in the save folder).' % (len(items), lines, fmt_bytes(total), fmt_bytes(plan.get('free')))
                if plan.get('tooBig'): msg = 'Too big: these add-ons need %s in total, only %s free.\n\n%s\n\nDownload anyway?' % (fmt_bytes(total), fmt_bytes(plan.get('free')), lines)
                m = QMessageBox(QMessageBox.Icon.Warning if plan.get('tooBig') else QMessageBox.Icon.Question, 'AIME', msg, QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, self)
                m.setDefaultButton(QMessageBox.StandardButton.No if plan.get('tooBig') else QMessageBox.StandardButton.Yes)
                if m.exec() != QMessageBox.StandardButton.Yes: return
            def done(r, e):
                if e: QMessageBox.warning(self, 'AIME', 'Could not start: %s' % e); return
                err = (r or {}).get('error') or ''
                if err: QMessageBox.warning(self, 'AIME', err)
                self.refresh(False); self.timer.start(1500)
            self.main.run_bg_http('POST', '/api/addons/download-many', {'ids': ids, 'force': bool(force) or bool(plan.get('tooBig'))}, 60, done)
        self.main.run_bg_http('POST', '/api/addons/plan', {'ids': ids}, 60, planned)

    def cancel(self):
        pick = self.selected() or ([self.current()] if self.current() else [])
        if not pick: self.main.run_bg_http('POST', '/api/addons/cancel', {'all': True}, 15, lambda r, e: self.refresh(False)); return   # nothing picked: stop every download
        left = [a['id'] for a in pick]
        for i in left: self.main.run_bg_http('POST', '/api/addons/cancel', {'id': i}, 15, lambda r, e: self.refresh(False))

    def remove(self):
        many = [a for a in self.selected() if a.get('installed')]
        if len(many) > 1:
            if QMessageBox.question(self, 'AIME', 'Remove these %d add-ons from this computer?\n\n%s' % (len(many), '\n'.join('• ' + a['name'] for a in many))) == QMessageBox.StandardButton.Yes:
                for a in many: self.main.run_bg_http('POST', '/api/addons/remove', {'id': a['id']}, 30, lambda r, e: self.refresh(True))
            return
        a = many[0] if many else self.current()
        if a and a.get('installed') and QMessageBox.question(self, 'AIME', 'Remove %s from this computer?' % a['name']) == QMessageBox.StandardButton.Yes:
            self.main.run_bg_http('POST', '/api/addons/remove', {'id': a['id']}, 30, lambda r, e: self.refresh(True))

    # ---- features
    def security(self):
        lan = self.sec_lan.isChecked()
        if lan and QMessageBox.question(self, 'AIME', 'Scan your own local network for open ports?\n\nOnly do this on a network you own or run.') != QMessageBox.StandardButton.Yes: return
        self.sec_view.start('/api/security/scan', {'lan': lan}, 'Starting the security check…', security_text)

    def z_begin(self, step):
        import time, uuid
        self.z_rid = uuid.uuid4().hex; self.z_t0 = time.monotonic(); self.z_step = step
        self.zout.show(); self.zout.setPlainText(step); self.z_cancel.setEnabled(True); self.z_paint(); self.z_timer.start(1000)
        return self.z_rid

    def z_paint(self):
        import time
        from botspage import fmt_secs
        self.z_status.setText('⏳ %s  (%s elapsed)' % (self.z_step, fmt_secs(time.monotonic() - self.z_t0)))

    def z_tick(self):
        if not self.z_rid: return
        self.z_paint(); rid = self.z_rid
        self.main.run_bg_http('GET', '/api/bots/progress?id=' + rid, None, 5, lambda r, e: self.z_progress(rid, r, e))

    def z_progress(self, rid, r, e):
        if rid != self.z_rid or e or not isinstance(r, dict): return
        if r.get('step'): self.z_step = r['step']
        steps = r.get('steps') or []
        if len(steps) > 1:
            from botspage import fmt_secs
            self.zout.setPlainText('\n'.join('%s  %s' % (fmt_secs((x.get('at') or 0) / 1000), x.get('text', '')) for x in steps))
        self.z_paint()

    def z_end(self, rid):
        import time
        from botspage import fmt_secs
        if rid != self.z_rid: return None
        t = fmt_secs(time.monotonic() - self.z_t0); self.z_rid = ''; self.z_timer.stop(); self.z_cancel.setEnabled(False)
        return t

    def zim_titles(self):
        """Search: quick title/name search of the ZIM files (same as the Library tab's ZIM title search)."""
        q = self.zq.text().strip()
        if not q or self.z_rid: return
        rid = self.z_begin('Searching ZIM titles…')
        def done(r, e):
            t = self.z_end(rid)
            if t is None: return
            if e: self.z_status.setText('Failed after %s' % t); self.zout.setPlainText('Failed: %s' % e); return
            res = (r or {}).get('results') or []
            lines = ['%s  →  %s' % (str(x.get('file', '')).rsplit('/', 1)[-1], x.get('title') or x.get('path') or '') for x in res]
            self.z_status.setText('Done in %s: %d title match(es) in %d ZIM file(s)' % (t, len(res), (r or {}).get('files', 0)))
            self.zout.setPlainText('\n'.join(lines) or 'No title matches.')
        self.main.run_bg_http('GET', '/api/zim/search?' + urllib.parse.urlencode({'q': q}), None, 120, done)

    def zim_search(self):
        """Search inside zims: Xapian full-text search."""
        q = self.zq.text().strip()
        if not q or self.z_rid: return
        rid = self.z_begin('Searching inside your ZIM files…')
        def done(r, e):
            t = self.z_end(rid)
            if t is None: return
            if e: self.z_status.setText('Failed after %s' % t); self.zout.setPlainText('Failed: %s' % e); return
            if (r or {}).get('cancelled'): self.z_status.setText('Cancelled after %s' % t); self.zout.setPlainText(r.get('answer') or 'Cancelled.'); return
            if (r or {}).get('error'): self.z_status.setText('Failed after %s' % t); self.zout.setPlainText('Failed: %s' % r['error']); return
            res = (r or {}).get('results') or []
            lines = ['%s  →  %s' % (x['file'].rsplit('/', 1)[-1], x['path']) if x.get('path') else '%s: %s' % (x['file'].rsplit('/', 1)[-1], x.get('error')) for x in res]
            self.z_status.setText('Done in %s: %d match(es) inside %d ZIM file(s)' % (t, sum(1 for x in res if x.get('path')), (r or {}).get('files', 0)))
            self.zout.setPlainText('\n'.join(lines) or 'No matches.')
        self.main.run_bg_http('POST', '/api/zim/fulltext', {'q': q, 'runId': rid}, 1800, done)

    def zim_cancel(self):
        if not self.z_rid: return
        self.z_cancel.setEnabled(False); self.z_step = 'Cancelling…'; self.z_paint()
        self.main.run_bg_http('POST', '/api/bots/cancel', {'id': self.z_rid}, 10, lambda r, e: None)

    def load_maps(self):
        def done(r, e):
            if e or not isinstance(r, dict): return
            self.show_maps(r)
        self.main.run_bg_http('GET', '/api/maps', None, 15, done)

    def show_maps(self, r):
            self.port = r.get('port') or 0
            if not self.region.count():
                for g in r.get('regions') or []: self.region.addItem('%s (zoom up to %d)' % (g['name'], g['maxzoom']), g['id'])
            self.maps.clear()
            for m in r.get('maps') or []: self.maps.addItem('%s (%s)' % (m['name'], fmt_bytes(m['bytes'])), m['name'])

    def map_get(self, dry):
        rid = self.region.currentData()
        if not rid: return
        def text(r):
            if r.get('dry'): return 'This map needs about %s (%s free).' % (fmt_bytes(r.get('size')), fmt_bytes(r.get('free')))
            if r.get('done'): QTimer.singleShot(0, self.load_maps); return 'Map saved: %s (%s). Pick it below and press Open map.' % (r.get('name'), fmt_bytes(r.get('bytes')))
            return r.get('answer') or ('Failed: %s' % r.get('error'))
        self.map_view.start('/api/maps/extract', {'region': rid, 'dry': dry}, 'Finding the newest world map…', text)

    def open_map(self):
        # 2.8.5 fix1: ask again which maps are saved, so a map that finished downloading is found even if the list was not refreshed
        want = self.maps.currentData()
        def done(r, e):
            maps = (r or {}).get('maps') or [] if not e and isinstance(r, dict) else []
            if not e and isinstance(r, dict): self.show_maps(r)
            if not maps: QMessageBox.information(self, 'AIME', 'Download a map first.'); return
            n = want if any(m.get('name') == want for m in maps) else maps[0]['name']
            port = (r or {}).get('port') or self.port
            if not port: QMessageBox.information(self, 'AIME', 'AIME could not find its own web address for the map.'); return
            open_web(self, 'AIME Maps: ' + n, 'http://127.0.0.1:%d/maps/view/%s' % (port, n))
        self.main.run_bg_http('GET', '/api/maps', None, 15, done)

    def make_image(self):
        p = self.iprompt.text().strip()
        if not p: return
        def text(r):
            if r.get('file'):
                pm = QPixmap(r['file'])
                if not pm.isNull(): self.ipic.setPixmap(pm.scaledToWidth(min(512, pm.width()), Qt.TransformationMode.SmoothTransformation))
                return 'Saved to ' + r['file']
            return r.get('answer') or ('Failed: %s' % (r.get('error') or 'no picture was made'))
        self.iview.start('/api/image/make', {'prompt': p}, 'Starting the image engine…', text)

    def browser(self):
        goal = self.bgoal.text().strip()
        if not goal: return
        self._bw = BrowserAgent(self, self.main, goal); self._bw.show()


def open_web(parent, title, url):
    try:
        from PyQt6.QtWebEngineWidgets import QWebEngineView
    except Exception as ex:
        QMessageBox.warning(parent, 'AIME', 'The web view is not available: %s' % ex); return None
    d = QDialog(parent); d.setWindowTitle(title); d.resize(1000, 720); lay = QVBoxLayout(d); w = QWebEngineView(d); lay.addWidget(w); w.load(QUrl(url)); d.show(); parent._web = d
    return d


COLLECT = r"""(()=>{let n=0;const els=[];document.querySelectorAll('a[href],button,input,textarea,select,[role=button]').forEach(e=>{const r=e.getBoundingClientRect();if(r.width<1||r.height<1)return;n++;e.setAttribute('data-aime-n',n);els.push({n,tag:e.tagName.toLowerCase(),type:e.type||'',text:(e.innerText||e.value||e.placeholder||e.getAttribute('aria-label')||e.title||'').trim().slice(0,80)})});return JSON.stringify({url:location.href,title:document.title,text:document.body?document.body.innerText.slice(0,5000):'',elements:els.slice(0,80)})})()"""


def action_js(a):
    n = int(a.get('n', 0)); sel = 'document.querySelector(\'[data-aime-n="%d"]\')' % n
    if a['do'] == 'click': return '(()=>{const e=%s;if(!e)return "missing";e.click();return "ok"})()' % sel
    if a['do'] == 'type':
        return ('(()=>{const e=%s;if(!e)return "missing";if((e.type||"")=="password")return "refused";e.focus();e.value=%s;e.dispatchEvent(new Event("input",{bubbles:true}));e.dispatchEvent(new Event("change",{bubbles:true}));%s return "ok"})()'
                % (sel, json.dumps(a.get('text', '')), 'if(e.form){e.form.requestSubmit?e.form.requestSubmit():e.form.submit()}else{e.dispatchEvent(new KeyboardEvent("keydown",{key:"Enter",bubbles:true}))}' if a.get('enter') else ''))
    if a['do'] == 'scroll': return 'window.scrollBy(0, window.innerHeight*0.8);"ok"'
    if a['do'] == 'back': return 'history.back();"ok"'
    return '"ok"'


def describe(a):
    d = a.get('do')
    if d == 'open': return 'Open %s' % a.get('url')
    if d == 'click': return 'Click item [%s]' % a.get('n')
    if d == 'type': return 'Type "%s" into item [%s]%s' % (a.get('text', ''), a.get('n'), ' and press Enter' if a.get('enter') else '')
    if d == 'scroll': return 'Scroll down'
    if d == 'back': return 'Go back'
    return 'Done: %s' % a.get('answer', '')


class BrowserAgent(QDialog):
    MAX = 15

    def __init__(self, parent, main, goal):
        super().__init__(parent); self.main = main; self.goal = goal; self.history = []; self.pending = None; self.steps = 0; self.stopped = False
        self.setWindowTitle('AIME Browser: ' + goal[:60]); self.resize(1100, 800); v = QVBoxLayout(self)
        from PyQt6.QtWebEngineWidgets import QWebEngineView
        self.web = QWebEngineView(self); v.addWidget(self.web, 1)
        self.say = QLabel('Starting…'); self.say.setWordWrap(True); v.addWidget(self.say)
        r = QHBoxLayout(); self.auto = QCheckBox("Don't ask each step"); r.addWidget(self.auto); r.addStretch(1); self.go = QPushButton('Do it'); self.go.clicked.connect(self.approve); self.stop_b = QPushButton('Stop'); self.stop_b.clicked.connect(self.stop); r.addWidget(self.go); r.addWidget(self.stop_b); v.addLayout(r)
        self.web.loadFinished.connect(lambda ok: QTimer.singleShot(600, self.look))
        self.web.load(QUrl('https://html.duckduckgo.com/html/'))

    def look(self):
        if self.stopped or self.pending: return
        self.web.page().runJavaScript(COLLECT, self.ask)

    def ask(self, page_json):
        if self.stopped or self.pending: return
        try: page = json.loads(page_json or '{}')
        except Exception: page = {}
        self.steps += 1
        if self.steps > self.MAX: self.say.setText('Stopped after %d steps. Ask again with a narrower goal.' % self.MAX); return
        self.say.setText('Thinking about step %d…' % self.steps); self.pending = {'do': 'wait'}
        self.main.run_bg_http('POST', '/api/browser/step', {'goal': self.goal, 'page': page, 'history': self.history}, 320, self.got)

    def got(self, r, e):
        if self.stopped: return
        if e: self.pending = None; self.say.setText('The model did not answer: %s' % e); return
        a = (r or {}).get('action') or {'do': 'done', 'answer': 'No action.'}; self.pending = a
        if a['do'] == 'done': self.say.setText('✅ ' + describe(a)); self.go.setEnabled(False); return
        self.say.setText('Next step %d: %s' % (self.steps, describe(a))); self.go.setEnabled(True)
        if self.auto.isChecked(): QTimer.singleShot(400, self.approve)

    def approve(self):
        a = self.pending
        if not a or a.get('do') in ('wait', 'done') or self.stopped: return
        self.history.append(a); self.pending = None; self.go.setEnabled(False)
        if a['do'] == 'open': self.web.load(QUrl(a['url'])); return
        self.web.page().runJavaScript(action_js(a), lambda res: QTimer.singleShot(1800, self.look))

    def stop(self):
        self.stopped = True; self.pending = None; self.say.setText('Stopped. Nothing more will be clicked.'); self.go.setEnabled(False)


def _weekly_show(self, r, e):
    if e or not isinstance(r, dict): return
    self.weekly.blockSignals(True); self.weekly.setChecked(bool(r.get('enabled'))); self.weekly.blockSignals(False)
    import time
    fmt = lambda t: time.strftime('%b %d %H:%M', time.localtime(t / 1000)) if t else 'never'
    ch = r.get('changes') or []
    self.weekly_lbl.setText('Weekly check: %s. Last run: %s.%s\n%s' % ('on' if r.get('enabled') else 'off', fmt(r.get('lastRun')), (' Next: %s.' % fmt(r.get('nextRun'))) if r.get('enabled') else '', '\n'.join('• ' + c.get('text', '') for c in ch) or 'No changes recorded yet.'))


def _weekly_refresh(self): self.main.run_bg_http('GET', '/api/security/schedule', None, 15, lambda r, e: _weekly_show(self, r, e))
def _weekly_toggle(self, on): self.main.run_bg_http('POST', '/api/security/schedule', {'enabled': bool(on)}, 15, lambda r, e: _weekly_show(self, r, e))
def _weekly_now(self):
    self.weekly_lbl.setText('Running the weekly check…')
    self.main.run_bg_http('POST', '/api/security/schedule', {'runNow': True}, 900, lambda r, e: _weekly_show(self, r, e))


ExtrasBox.weekly_refresh = _weekly_refresh; ExtrasBox.weekly_toggle = _weekly_toggle; ExtrasBox.weekly_now = _weekly_now
