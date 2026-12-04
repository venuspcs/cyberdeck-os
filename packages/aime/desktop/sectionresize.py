"""One vertical grip under a list. Dragging changes that list's height only.

The height is saved on this computer and restored the next time AIME opens.
The grip does not resize sideways.
"""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPainter, QPen
from PyQt6.QtWidgets import QScrollArea, QSizePolicy, QVBoxLayout, QWidget

from local_ai.layout import load_height, save_height

GRIP_H = 16
MAX_H = 1600


class HeightGrip(QWidget):
    def __init__(self, section, label):
        super().__init__(section)
        self.section = section
        self.setObjectName('sectionGrip')
        self.setFixedHeight(GRIP_H)
        self.setCursor(Qt.CursorShape.SizeVerCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setToolTip('Drag up or down to resize. The height is remembered.')
        self.setAccessibleName('Resize ' + label)
        self._anchor = None
        self._start = 0

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._anchor = event.globalPosition().y()
            self._start = self.section.height()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._anchor is None:
            return
        delta = event.globalPosition().y() - self._anchor
        self.section.apply_height(self._start + delta)

    def mouseReleaseEvent(self, event):
        if self._anchor is not None:
            self._anchor = None
            self.section.persist()
        super().mouseReleaseEvent(event)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), self.palette().mid())
        painter.setPen(QPen(self.palette().windowText(), 2))
        mid_y = self.height() // 2
        cx = self.width() // 2
        for step in (-10, 0, 10):
            painter.drawLine(cx + step - 4, mid_y, cx + step + 4, mid_y)


def scroll_vertical(widget):
    """Let a tall stack scroll up and down, not sideways."""
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    scroll.setWidget(widget)
    return scroll


class VerticalSection(QWidget):
    """A list or log with its own bottom grip. Height is vertical only."""

    def __init__(self, key, content, default=180, minimum=88, label=''):
        super().__init__()
        self.key = key
        self._minimum = minimum
        self._height = max(minimum, load_height(key, default))
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        content.setMinimumHeight(0)
        content.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout.addWidget(content, 1)
        self.grip = HeightGrip(self, label or key)
        layout.addWidget(self.grip)
        self.apply_height(self._height)

    def apply_height(self, height):
        height = int(max(self._minimum, min(MAX_H, height)))
        self._height = height
        self.setFixedHeight(height)
        return height

    def persist(self):
        save_height(self.key, self._height)
