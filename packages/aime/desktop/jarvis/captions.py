"""On-screen captions of everything AIME says. A click-through, never-focused overlay (it can never steal focus)."""
from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget
from . import kwin, theme

TITLE = 'AIME Captions'
POSITIONS = ('bottom-center', 'bottom-left', 'bottom-right', 'top-center', 'top-left', 'top-right')
CONTRASTS = {'normal': None,   # 'normal' follows the theme (text, background, accent border)
              'high': ('#ffffff', 'rgba(0,0,0,255)', '#ffffff'), 'inverted': ('#000000', 'rgba(255,212,0,255)', '#000000')}


class CaptionOverlay(QWidget):
    def __init__(self, jcfg):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowTransparentForInput | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setWindowTitle(TITLE); self.setStyleSheet('CaptionOverlay { background: transparent; }'); self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating); self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.label = QLabel(); self.label.setWordWrap(True); self.label.setAlignment(Qt.AlignmentFlag.AlignCenter); self.label.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        v = QVBoxLayout(self); v.setContentsMargins(0, 0, 0, 0); v.addWidget(self.label)
        self.hide_timer = QTimer(self); self.hide_timer.setSingleShot(True); self.hide_timer.timeout.connect(self.hide)
        self.text = ''; self.cfg = jcfg['captions']; self._pinned = None; self.apply(jcfg)

    def apply(self, jcfg):
        self.cfg = jcfg['captions']; fg, bg, bd = CONTRASTS.get(self.cfg.get('contrast', 'normal')) or self.themed(jcfg)
        self.label.setStyleSheet(f'QLabel {{ color: {fg}; background: {bg}; border: 2px solid {bd}; border-radius: 12px; padding: 10px 18px; font-size: {int(self.cfg.get("size", 22))}px; font-weight: 500; }}')
        self.setFixedWidth(min(900, int(self._screen().availableGeometry().width() * 0.7))); self._place()

    @staticmethod
    def themed(jcfg):
        c = theme.active_colors(jcfg); r, g, b = theme.rgb(c['bg'])
        return c['text'], f'rgba({r},{g},{b},215)', c['accent']

    def _screen(self): return QApplication.primaryScreen()

    def _place(self):
        self.adjustSize(); g = self._screen().availableGeometry(); pos = self.cfg.get('position', 'bottom-center'); m = 36
        x = g.left() + (g.width() - self.width()) // 2 if pos.endswith('center') else g.left() + m if pos.endswith('left') else g.right() - self.width() - m
        y = g.top() + m if pos.startswith('top') else g.bottom() - self.height() - m - 20
        self.move(x, y)
        rect = (x, y, self.width(), self.height())
        if self.isVisible() and rect != self._pinned:
            self._pinned = rect
            kwin.place(TITLE, x, y, self.width(), self.height()); kwin.keep_above(TITLE, True)

    def hideEvent(self, e):
        self._pinned = None
        super().hideEvent(e)

    def say(self, text, hold_ms=None):
        text = (text or '').strip()
        if not text: return
        words = text.split(); text = ' '.join(words[-38:]); self.label.setText(text); self.text = text
        if not self.isVisible(): self.show()
        self._place(); self.hide_timer.start(hold_ms or max(3500, 90 * len(text.split()) + 2500))

    def clear(self): self.hide_timer.stop(); self.hide()
