"""Type-to-AIME box that the text hotkey opens. Shown without any Qt raise/activate call; the keyboard focus comes from KWin right after the hotkey."""
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout, QWidget
from . import kwin, theme

TITLE = 'AIME Type'


class TextBox(QWidget):
    submitted = pyqtSignal(str)

    def __init__(self):
        super().__init__(None, Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setWindowTitle(TITLE); self.setFixedSize(640, 84)
        v = QVBoxLayout(self); v.setContentsMargins(14, 10, 14, 10)
        self.edit = QLineEdit(); self.edit.setPlaceholderText('Ask AIME…   Enter to send · Esc to close'); self.edit.setStyleSheet('QLineEdit { font-size: 18px; padding: 8px; }'); v.addWidget(self.edit)
        h = QLabel('Typing to AIME'); h.setObjectName('dim'); v.addWidget(h)
        self.apply_colors(theme.current())
        self.edit.returnPressed.connect(self._send)

    def apply_colors(self, c):
        '''Themed, and updated live when the theme changes.'''
        self.setStyleSheet(f"QWidget {{ background: {c['bg']}; color: {c['text']}; }} QLineEdit {{ border: 1px solid {c['accent']}; border-radius: 6px; }} QLabel#dim {{ color: {c['dim']}; }}")

    def popup(self):
        g = QApplication.primaryScreen().availableGeometry(); x, y = g.left() + (g.width() - self.width()) // 2, g.top() + g.height() // 4
        self.edit.clear(); self.move(x, y); self.show(); kwin.place(TITLE, x, y, self.width(), self.height()); kwin.activate(TITLE); self.edit.setFocus()

    def _send(self):
        t = self.edit.text().strip(); self.hide()
        if t: self.submitted.emit(t)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape: self.hide()
        else: super().keyPressEvent(e)
