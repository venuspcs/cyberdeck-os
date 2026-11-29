"""Consent + progress dialog for installing voice components (the only place anything is downloaded)."""
import threading
from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout
from . import deps


class _Run(QObject):
    line = pyqtSignal(str); done = pyqtSignal(str)


class InstallDialog(QDialog):
    def __init__(self, parent, steps):
        super().__init__(parent); self.setWindowTitle('Install AIME voice components'); self.resize(620, 420); self.steps = steps; self.ok = False
        v = QVBoxLayout(self); total = sum(s['mb'] for s in steps)
        v.addWidget(QLabel(f'<b>Voice needs to download about {total} MB. Nothing needs root.</b><br>It is installed for your user only, under ~/.local/share/aime. Nothing is sent anywhere; speech recognition and speech output run on this computer.'))
        self.log = QPlainTextEdit(); self.log.setReadOnly(True); self.log.setPlainText('\n'.join(f'• {s["text"]}  (~{s["mb"]} MB)' for s in steps)); v.addWidget(self.log, 1)
        row = QHBoxLayout(); self.go = QPushButton('Download and install'); self.cancel = QPushButton('Cancel'); row.addStretch(1); row.addWidget(self.cancel); row.addWidget(self.go); v.addLayout(row)
        self.cancel.clicked.connect(self.reject); self.go.clicked.connect(self.start); self.r = _Run(); self.r.line.connect(lambda t: self.log.appendPlainText(t)); self.r.done.connect(self.finished_install)

    def start(self):
        self.go.setEnabled(False); self.log.appendPlainText('\nstarting…')
        def work():
            try: deps.install(self.steps, lambda t: self.r.line.emit(t)); self.r.done.emit('')
            except Exception as e: self.r.done.emit(str(e))
        threading.Thread(target=work, daemon=True).start()

    def finished_install(self, err):
        if err: self.log.appendPlainText('\nFAILED: ' + err); self.go.setEnabled(True); self.go.setText('Try again')
        else: self.log.appendPlainText('\nAll set.'); self.ok = True; self.accept()
