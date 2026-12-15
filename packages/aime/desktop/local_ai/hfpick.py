"""AIME 2.8.0: pick the exact .gguf file from a Hugging Face repo (real sizes, fits this machine or not), then download it."""
import threading, traceback
from PyQt6.QtCore import QTimer, QObject, pyqtSignal
from PyQt6.QtWidgets import QDialog, QVBoxLayout, QLabel, QTableWidget, QTableWidgetItem, QPushButton, QHBoxLayout, QCheckBox, QMessageBox, QHeaderView


def gb(n): return '%.2f GB' % (float(n or 0) / 1e9)


class _Back(QObject):
    """2.8.1: own thread runner. The page's 'import aime_gui' loads a second copy of the GUI module whose
    dispatcher is None, so its bg() crashed the worker thread and the callback never ran (files never showed),
    and a callback with the wrong arguments aborted the whole app. Every callback here is guarded."""
    ready = pyqtSignal(object, object, object)

    def __init__(self, parent):
        super().__init__(parent); self.ready.connect(self._call)

    def _call(self, cb, res, err):
        try: cb(res, err)
        except Exception as e: traceback.print_exc(); print('AIME: Hugging Face dialog error:', e)

    def run(self, fn, cb):
        def work():
            try: res, err = fn(), None
            except Exception as e: res, err = None, e
            try: self.ready.emit(cb, res, err)
            except RuntimeError: pass   # dialog already closed
        threading.Thread(target=work, daemon=True).start()


class HfPickDialog(QDialog):
    def __init__(self, parent, http, bg, repo, say, on_done=None, prefer_quant=None):
        super().__init__(parent); self._back = _Back(self)
        # 2.9.3: strip owner/name:QUANT so the HF list API gets a clean repo id
        raw = str(repo or '')
        prefer_quant = prefer_quant or ''
        if ':' in raw.rsplit('/', 1)[-1]:
            base_repo, tag = raw.rsplit(':', 1)
            prefer_quant = prefer_quant or tag
            raw = base_repo
        self.http, self.repo, self.say, self.on_done = http, raw, say, on_done
        self.prefer_quant = (prefer_quant or '').strip()
        self.bg = self._back.run; self.setWindowTitle('Pick a file from ' + self.repo); self.resize(900, 460)
        v = QVBoxLayout(self); self.info = QLabel('Reading the file list from Hugging Face…'); self.info.setWordWrap(True); v.addWidget(self.info)
        self.t = QTableWidget(0, 4); self.t.setHorizontalHeaderLabels(['File', 'Size', 'Quant', 'This machine']); self.t.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch); self.t.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows); v.addWidget(self.t, 1)
        row = QHBoxLayout(); self.mm = QCheckBox('Show vision projector (mmproj) files'); self.mm.toggled.connect(self.load); row.addWidget(self.mm); row.addStretch(1)
        self.dl = QPushButton('Download this file'); self.dl.clicked.connect(self.download); row.addWidget(self.dl)
        self.cancel = QPushButton('Cancel download'); self.cancel.setEnabled(False); self.cancel.clicked.connect(self.cancel_download); row.addWidget(self.cancel); v.addLayout(row)
        self.busy = False; self.bgmode = False; self.files = []; self.timer = QTimer(self); self.timer.timeout.connect(self.poll); self.load()

    def load(self):
        import urllib.parse
        q = urllib.parse.urlencode({'repo': self.repo, 'mmproj': '1' if self.mm.isChecked() else '0'})
        self.bg(lambda: self.http('GET', '/api/hf/files?' + q, timeout=30), self.show_files)

    def show_files(self, r, e):
        if e or not isinstance(r, dict): self.info.setText('Could not list the files: %s' % (e or 'no answer')); return
        if r.get('error'): self.info.setText('Could not list the files: %s' % r['error']); return
        self.files = r.get('files') or []
        self.t.setRowCount(len(self.files))
        for i, f in enumerate(self.files):
            for j, val in enumerate([f['file'], gb(f['sizeBytes']), f.get('quant', ''), ('fits' if f.get('fit') else 'too big') + (' (split file)' if f.get('split') else '')]):
                it = QTableWidgetItem(val); it.setToolTip(f.get('why', '')); self.t.setItem(i, j, it)
        if not self.files: self.info.setText('No .gguf model files found in %s.' % self.repo); return
        prefer = (self.prefer_quant or r.get('preferQuant') or '').strip()
        picked = -1
        if prefer:
            for i, f in enumerate(self.files):
                q = str(f.get('quant') or '')
                name = str(f.get('file') or '')
                if q.upper() == prefer.upper() or prefer.upper() in name.upper().replace('.GGUF', ''):
                    picked = i; break
            if picked < 0:
                pref_u = prefer.upper().replace('-', '_')
                for i, f in enumerate(self.files):
                    if pref_u in str(f.get('file') or '').upper().replace('-', '_'):
                        picked = i; break
        if picked >= 0:
            self.t.selectRow(picked)
            self.info.setText('%d model files. Preferred %s is selected — click Download, or pick another.' % (len(self.files), prefer))
        else:
            self.info.setText('%d model files.%s Pick one exact file.' % (len(self.files), (' %d vision projector files hidden.' % r['mmproj']) if r.get('mmproj') and not self.mm.isChecked() else ''))

    def download(self):
        i = self.t.currentRow()
        if not (0 <= i < len(self.files)): return
        f = self.files[i]
        if self.busy: return
        if not f.get('fit'):
            if not self.confirm_too_big(f): return
        elif QMessageBox.question(self, 'AIME', 'Download %s (%s)?' % (f['file'], gb(f['sizeBytes']))) != QMessageBox.StandardButton.Yes: return
        self.busy = True; self.dl.setEnabled(False); self.cancel.setEnabled(True); self.info.setText('Downloading %s…' % f['file']); self.want = f['file']
        self.bg(lambda: self.http('POST', '/api/engine/hf', {'repo': self.repo, 'file': f['file'], 'consent': True}, timeout=86400), self.dl_done)
        self.timer.start(2000)

    def confirm_too_big(self, f):
        '''2.8.3: a file marked "too big" needs an explicit yes (the default answer is No).'''
        m = QMessageBox(QMessageBox.Icon.Warning, 'AIME: too big for this machine', '%s is %s and is marked TOO BIG for this machine.\n\nIt may not load, may be very slow, or may freeze this computer while it tries. Download it anyway?' % (f['file'], gb(f['sizeBytes'])), QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, self)
        m.setDefaultButton(QMessageBox.StandardButton.No); m.setEscapeButton(QMessageBox.StandardButton.No)
        return m.exec() == QMessageBox.StandardButton.Yes

    def cancel_download(self):
        '''2.8.3: stop the download; the server deletes the partial file.'''
        if not self.busy: return
        self.cancel.setEnabled(False); self.info.setText('Cancelling…')
        self.bg(lambda: self.http('POST', '/api/engine/hf/cancel', {'repo': self.repo, 'file': getattr(self, 'want', '')}, timeout=15), lambda r, e: None)

    def reject(self):
        '''2.8.3: the window can always be closed. While a download runs it asks: cancel it, or keep it going in the background.'''
        if not self.busy: self.timer.stop(); return super().reject()
        m = QMessageBox(QMessageBox.Icon.Question, 'AIME', 'A download is still running (%s).\n\nCancel it (the partial file is deleted), or keep downloading in the background?' % getattr(self, 'want', ''), QMessageBox.StandardButton.NoButton, self)
        c = m.addButton('Cancel the download', QMessageBox.ButtonRole.DestructiveRole); k = m.addButton('Keep downloading in the background', QMessageBox.ButtonRole.AcceptRole); s = m.addButton('Stay here', QMessageBox.ButtonRole.RejectRole)
        m.setDefaultButton(k); m.setEscapeButton(s); m.exec(); b = m.clickedButton()
        if b is c: self.cancel_download(); self.timer.stop(); return super().reject()
        if b is k: self.bgmode = True; self.timer.stop(); self.say('Downloading %s in the background. You will see a message here when it finishes.' % getattr(self, 'want', '')); return super().reject()

    def poll(self):
        def show(r, e):
            for j in (r or []):
                if j.get('file') == getattr(self, 'want', '') and j.get('total'): self.info.setText('Downloading %s: %s of %s' % (j['file'], gb(j.get('got')), gb(j.get('total'))))
        self.bg(lambda: self.http('GET', '/api/engine/hf', timeout=10), show)

    def dl_done(self, r, e):
        self.timer.stop(); self.busy = False; self.dl.setEnabled(True); self.cancel.setEnabled(False)
        if 'cancelled' in str(e or (r or {}).get('error', '') if isinstance(r, dict) else e or ''):
            msg = 'Download cancelled. The partial file was deleted.'; self.info.setText(msg)
            if self.bgmode: self.say(msg)
            return
        if e or not isinstance(r, dict) or r.get('error'):
            msg = 'Download FAILED: %s' % (e or (r or {}).get('error') or 'no answer'); self.info.setText(msg); self.say(msg); return
        import os
        msg = 'Download finished: %s (%s). Start it in Library > Engine as gguf:%s' % (r.get('file'), gb(r.get('got')), os.path.basename(r.get('dest', '')))
        self.info.setText(msg); self.say(msg)
        if self.on_done:
            try: self.on_done(r)
            except Exception: traceback.print_exc()
