"""Tiny vector icon buttons (mic, speaker, gear, power) so the HUD needs no icon theme or emoji font."""
from PyQt6.QtCore import QPointF, QRectF, Qt, QSize
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QAbstractButton


class IconButton(QAbstractButton):
    def __init__(self, kind, tip, parent=None, checkable=False, size=30):
        super().__init__(parent); self.kind = kind; self.setCheckable(checkable); self.setToolTip(tip); self.setAccessibleName(tip)
        self.setFixedSize(size, size); self.setCursor(Qt.CursorShape.PointingHandCursor); self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        from . import theme
        self.accent = QColor(theme.current()['accent']); self.alert = QColor(theme.current()['bad'])

    def set_accent(self, accent, alert=None):
        self.accent = QColor(accent)
        if alert: self.alert = QColor(alert)
        self.update()

    def sizeHint(self): return QSize(self.width(), self.height())

    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        on = self.isChecked(); hot = self.underMouse() or self.hasFocus()
        col = self.alert if (on and self.kind in ('mic', 'speaker')) else self.accent
        p.setPen(QPen(QColor(col.red(), col.green(), col.blue(), 255 if hot or on else 150), 1.2))
        p.setBrush(QColor(col.red(), col.green(), col.blue(), 40 if on else 14 if hot else 0)); p.drawRoundedRect(r, 7, 7)
        c = r.center(); pen = QPen(col, 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin); p.setPen(pen); p.setBrush(Qt.BrushStyle.NoBrush)
        s = r.width() / 30
        if self.kind == 'mic':
            p.drawRoundedRect(QRectF(c.x() - 3.2 * s, c.y() - 8 * s, 6.4 * s, 11 * s), 3.2 * s, 3.2 * s)
            path = QPainterPath(); path.moveTo(c.x() - 6 * s, c.y() - 1 * s); path.arcTo(QRectF(c.x() - 6 * s, c.y() - 7 * s, 12 * s, 12 * s), 180, 180); p.drawPath(path)
            p.drawLine(QPointF(c.x(), c.y() + 5 * s), QPointF(c.x(), c.y() + 8.5 * s)); p.drawLine(QPointF(c.x() - 3 * s, c.y() + 8.5 * s), QPointF(c.x() + 3 * s, c.y() + 8.5 * s))
        elif self.kind == 'speaker':
            path = QPainterPath(); path.moveTo(c.x() - 7 * s, c.y() - 3 * s); path.lineTo(c.x() - 3 * s, c.y() - 3 * s); path.lineTo(c.x() + 2 * s, c.y() - 7 * s); path.lineTo(c.x() + 2 * s, c.y() + 7 * s); path.lineTo(c.x() - 3 * s, c.y() + 3 * s); path.lineTo(c.x() - 7 * s, c.y() + 3 * s); path.closeSubpath(); p.drawPath(path)
            if on: p.drawLine(QPointF(c.x() + 5 * s, c.y() - 4 * s), QPointF(c.x() + 10 * s, c.y() + 4 * s)); p.drawLine(QPointF(c.x() + 10 * s, c.y() - 4 * s), QPointF(c.x() + 5 * s, c.y() + 4 * s))
            else:
                for k, rr in enumerate((4.5, 8)): p.drawArc(QRectF(c.x() + 1 * s - rr * s / 2, c.y() - rr * s, rr * s * 1.0 + 4 * s, rr * 2 * s), -50 * 16, 100 * 16)
        elif self.kind == 'gear':
            import math
            for k in range(8):
                a = k * math.pi / 4; p.drawLine(QPointF(c.x() + math.cos(a) * 5.5 * s, c.y() + math.sin(a) * 5.5 * s), QPointF(c.x() + math.cos(a) * 8.5 * s, c.y() + math.sin(a) * 8.5 * s))
            p.drawEllipse(c, 5.2 * s, 5.2 * s); p.drawEllipse(c, 2 * s, 2 * s)
        elif self.kind == 'power':
            p.drawArc(QRectF(c.x() - 7 * s, c.y() - 6 * s, 14 * s, 14 * s), 120 * 16, -300 * 16); p.drawLine(QPointF(c.x(), c.y() - 9 * s), QPointF(c.x(), c.y() - 1 * s))
        elif self.kind == 'close':
            p.drawLine(QPointF(c.x() - 5 * s, c.y() - 5 * s), QPointF(c.x() + 5 * s, c.y() + 5 * s)); p.drawLine(QPointF(c.x() + 5 * s, c.y() - 5 * s), QPointF(c.x() - 5 * s, c.y() + 5 * s))
        elif self.kind == 'mini':
            p.drawRoundedRect(QRectF(c.x() - 8 * s, c.y() - 7 * s, 16 * s, 14 * s), 2 * s, 2 * s); p.drawRoundedRect(QRectF(c.x() + 0.5 * s, c.y() + 0.5 * s, 6 * s, 4.5 * s), 1 * s, 1 * s)
        elif self.kind == 'stop':
            p.setBrush(col); p.drawRoundedRect(QRectF(c.x() - 5 * s, c.y() - 5 * s, 10 * s, 10 * s), 1.5 * s, 1.5 * s); p.setBrush(Qt.BrushStyle.NoBrush)
        elif self.kind == 'eye':
            path = QPainterPath(); path.moveTo(c.x() - 9 * s, c.y()); path.quadTo(c.x(), c.y() - 9 * s, c.x() + 9 * s, c.y()); path.quadTo(c.x(), c.y() + 9 * s, c.x() - 9 * s, c.y()); p.drawPath(path); p.drawEllipse(c, 2.8 * s, 2.8 * s)
        p.end()
