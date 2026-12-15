"""Windows for Eyes and Hands: the region picker, the per-action approval window and the enable-control confirmation."""
from PyQt6.QtCore import QPoint, QRect, QTimer, Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPen
from PyQt6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget, QApplication
from ..theme import wrap_label, current as theme_current


class RegionPicker(QWidget):
    """Full-screen picture of the desktop; drag a rectangle, Esc cancels. Result in screenshot pixels. Opened only because the user asked AIME to look at part of the screen."""
    def __init__(self, image_path):
        super().__init__(None, Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint); self.img = QImage(image_path); self.a = self.b = None; self.result = None; self.loop = None
        self.setWindowTitle('AIME: choose a region'); self.setCursor(Qt.CursorShape.CrossCursor); self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def scale(self): return self.img.width() / max(1, self.width())

    def paintEvent(self, e):
        p = QPainter(self); p.drawImage(self.rect(), self.img); p.fillRect(self.rect(), QColor(0, 0, 0, 120))
        if self.a and self.b:
            r = QRect(self.a, self.b).normalized(); p.drawImage(r, self.img, QRect(int(r.x() * self.scale()), int(r.y() * self.scale()), int(r.width() * self.scale()), int(r.height() * self.scale())))
            p.setPen(QPen(QColor(theme_current()['accent']), 2)); p.drawRect(r)
        p.setPen(QColor(theme_current()['accent'])); p.drawText(18, 28, 'Drag to choose what AIME should look at.  Esc to cancel.')

    def mousePressEvent(self, e): self.a = e.position().toPoint(); self.b = self.a; self.update()
    def mouseMoveEvent(self, e):
        if self.a: self.b = e.position().toPoint(); self.update()
    def mouseReleaseEvent(self, e):
        if self.a:
            r = QRect(self.a, e.position().toPoint()).normalized(); s = self.scale()
            self.result = (int(r.x() * s), int(r.y() * s), int(r.width() * s), int(r.height() * s)) if r.width() > 6 and r.height() > 6 else None
            self.close()
    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape: self.result = None; self.close()
    def closeEvent(self, e):
        super().closeEvent(e)
        if self.loop: self.loop.quit()

    def pick(self):
        from PyQt6.QtCore import QEventLoop
        self.loop = QEventLoop(); self.showFullScreen(); self.loop.exec(); return self.result


class ApprovalDialog(QDialog):
    """Shown for EVERY control action. The default (and Esc, and closing the window, and the 60 s timeout) is Deny. Approve is disabled for a moment so a stray Enter cannot approve."""
    def __init__(self, parent, text, backend, note, timeout=60):
        super().__init__(parent); self.setWindowTitle('AIME wants to control your computer'); self.setModal(True); self.approved = False; self.left = timeout
        v = QVBoxLayout(self); v.setSpacing(10)
        t = QLabel('<b>AIME wants to:</b>'); v.addWidget(t)
        a = QLabel(text); a.setWordWrap(True); a.setObjectName('ctl-action'); a.setTextFormat(Qt.TextFormat.PlainText); a.setStyleSheet('font-size: 18px; padding: 8px; border: 1px solid #ffb000; color: #ffb000;'); v.addWidget(a)
        v.addWidget(wrap_label(f'Runs as you, never as root, through {backend}. {note}. This one action only: it is logged.', 'dim'))
        row = QHBoxLayout(); self.no = QPushButton('Deny'); self.yes = QPushButton('Approve once'); self.yes.setEnabled(False); row.addStretch(1); row.addWidget(self.no); row.addWidget(self.yes); v.addLayout(row)
        self.no.setDefault(True); self.no.setAutoDefault(True); self.yes.setAutoDefault(False)
        self.no.clicked.connect(self.reject); self.yes.clicked.connect(self._ok)
        QTimer.singleShot(900, lambda: self.yes.setEnabled(True)); self.tick = QTimer(self); self.tick.timeout.connect(self._tick); self.tick.start(1000); self._tick(first=True)

    def _ok(self): self.approved = True; self.accept()
    def _tick(self, first=False):
        if not first: self.left -= 1
        self.no.setText(f'Deny ({self.left}s)')
        if self.left <= 0: self.reject()


class ConfirmControl(QDialog):
    def __init__(self, parent, backend, note):
        super().__init__(parent); self.setWindowTitle('Turn on mouse and keyboard control?'); v = QVBoxLayout(self)
        v.addWidget(wrap_label('AIME will be able to click, type and press keys <b>as you</b>, but only one action at a time and only after you press <b>Approve once</b> in a window that shows exactly what it will do. Nothing runs without that, never as root, and every action is logged to ~/.local/share/aime/control.log (typed text by length only).<br><br>' + f'Input tool: <b>{backend or "none found"}</b> — {note}.<br>Switch it off here at any time; it is off by default.', 'normal'))
        row = QHBoxLayout(); self.no = QPushButton('Keep it off'); self.yes = QPushButton('Turn on'); row.addStretch(1); row.addWidget(self.no); row.addWidget(self.yes); v.addLayout(row)
        self.no.setDefault(True); self.no.clicked.connect(self.reject); self.yes.clicked.connect(self.accept)
