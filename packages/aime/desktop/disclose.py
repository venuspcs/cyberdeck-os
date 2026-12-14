"""A settings section with a large chevron. The whole header row toggles it."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget
import themecolors

def header_style(c):
    """Style of a collapsible section header, from the theme colors."""
    return f"""
QFrame#discloseHeader {{
  background: {c['panel']};
  border: 2px solid {c['accent']};
  border-radius: 8px;
  min-height: 48px;
}}
QFrame#discloseHeader[hover="true"] {{
  background: {c['line']};
  border: 2px solid {c['focus']};
}}
QLabel#discloseTitle {{
  color: {c['text']};
  font-size: 18px;
  font-weight: 700;
  background: transparent;
}}
QLabel#discloseChevron {{
  color: {c['accent']};
  font-size: 28px;
  font-weight: 800;
  min-width: 40px;
  background: transparent;
}}
"""


class DisclosureHeader(QFrame):
    def __init__(self, title, toggle):
        super().__init__()
        self.setObjectName('discloseHeader')
        self.setStyleSheet(header_style(themecolors.current()))
        self.setMinimumHeight(48)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._toggle = toggle
        self._hover = False
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 8, 14, 8)
        self.title = QLabel(title)
        self.title.setObjectName('discloseTitle')
        self.chevron = QLabel('▼')
        self.chevron.setObjectName('discloseChevron')
        self.chevron.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.title, 1)
        lay.addWidget(self.chevron, 0)

    def restyle(self, c=None):
        '''Live theme change: repaint this header with the new colors.'''
        self.setStyleSheet(header_style(c or themecolors.current()))

    def set_open(self, open_):
        self.chevron.setText('▼' if open_ else '▶')
        self.setAccessibleName(self.title.text() + (' expanded' if open_ else ' collapsed'))

    def enterEvent(self, event):
        self._hover = True
        self.setProperty('hover', True)
        self.style().unpolish(self)
        self.style().polish(self)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self.setProperty('hover', False)
        self.style().unpolish(self)
        self.style().polish(self)
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._toggle()
        super().mouseReleaseEvent(event)


class Disclosure(QWidget):
    def __init__(self, title, body, parent=None):
        super().__init__(parent)
        self.setObjectName('disclose')
        self.body = body
        self._open = True
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 4, 0, 4)
        v.setSpacing(6)
        self.header = DisclosureHeader(title, self.toggle)
        v.addWidget(self.header)
        v.addWidget(body)
        self.header.set_open(True)

    def toggle(self):
        self.set_open(not self._open)

    def set_open(self, open_):
        self._open = bool(open_)
        self.body.setVisible(self._open)
        self.header.set_open(self._open)

    def is_open(self):
        return self._open


def wrap_box(box):
    """Turn a group box into a disclosure. The chevron replaces the tiny built-in mark."""
    title = box.title() or 'Section'
    box.setTitle('')
    box.setFlat(True)
    return Disclosure(title, box)
