"""AIME 2.8.0 first run: where AIME saves projects, library downloads and models. Nothing goes in the home folder unless picked."""
import os, glob, subprocess
from PyQt6.QtWidgets import QDialog, QVBoxLayout, QLabel, QListWidget, QPushButton, QHBoxLayout, QCheckBox, QFileDialog, QMessageBox


def drive_choices(user=None):
    user = user or os.environ.get('USER') or os.path.basename(os.path.expanduser('~'))
    out = []
    for pat in ['/media/%s/*' % user, '/run/media/%s/*' % user, '/mnt/*']:
        for d in sorted(glob.glob(pat)):
            if os.path.isdir(d) and os.access(d, os.W_OK): out.append(os.path.join(d, 'AIME'))
    return out


class PathsDialog(QDialog):
    def __init__(self, parent, http, st):
        super().__init__(parent); self.http, self.st = http, st; self.setWindowTitle('Where should AIME save your files?'); self.resize(640, 420)
        v = QVBoxLayout(self)
        lab = QLabel('AIME saves projects, downloaded libraries and models in one folder you choose. It makes Projects, Library and Downloads inside it. Pick a big drive if you have one.'); lab.setWordWrap(True); v.addWidget(lab)
        self.list = QListWidget(); self.home = os.path.join(st.get('home') or os.path.expanduser('~'), 'AIME')
        for d in drive_choices(): self.list.addItem(d)
        self.list.addItem(self.home); self.list.setCurrentRow(0); v.addWidget(self.list, 1)
        row = QHBoxLayout(); b = QPushButton('Other folder…'); b.clicked.connect(self.other); row.addWidget(b); row.addStretch(1); v.addLayout(row)
        self.migrate = QCheckBox('Move my files from ' + ', '.join(st.get('legacy') or []) + ' into it'); self.migrate.setChecked(True); self.migrate.setVisible(bool(st.get('legacy'))); v.addWidget(self.migrate)
        row = QHBoxLayout(); later = QPushButton('Later'); later.clicked.connect(self.reject); ok = QPushButton('Use this folder'); ok.clicked.connect(self.save); row.addStretch(1); row.addWidget(later); row.addWidget(ok); v.addLayout(row)

    def other(self):
        d = QFileDialog.getExistingDirectory(self, 'Pick a folder (AIME makes an AIME folder inside it)')
        if d: self.list.addItem(os.path.join(d, 'AIME')); self.list.setCurrentRow(self.list.count() - 1)

    def save(self):
        it = self.list.currentItem()
        if not it: return
        base = it.text(); pending = False
        if self.st.get('flatpak') and base == self.home and not os.path.isdir(base):
            subprocess.run(['flatpak-spawn', '--host', 'mkdir', '-p', base], timeout=10); pending = True
        try: r = self.http('POST', '/api/paths', {'base': base, 'migrate': self.migrate.isChecked() and self.migrate.isVisible(), 'pending': pending}, timeout=600)
        except Exception as e: QMessageBox.warning(self, 'AIME', 'AIME cannot use that folder: %s' % e); return
        msg = 'AIME now saves to %s.' % base
        if r.get('moved'): msg += ' Moved: ' + ', '.join(r['moved']) + '. The old empty folders can be deleted.'
        if pending: msg += ' Restart AIME once so it can open that folder.'
        QMessageBox.information(self, 'AIME', msg); self.accept()
