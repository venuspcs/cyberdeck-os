"""Small floating AIME window: orb, live transcript, mic / speaker / settings / quit. Frameless; never shown on its own."""
from PyQt6.QtCore import QPoint, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QTextBrowser, QVBoxLayout, QWidget
from . import kwin, theme
from .icons import IconButton
from .orb import OrbWidget

TITLE = 'AIME Mini'


class MiniWindow(QWidget):
    micToggled = pyqtSignal(bool); stopClicked = pyqtSignal(); muteToggled = pyqtSignal(bool); settingsClicked = pyqtSignal(); quitClicked = pyqtSignal(); closed = pyqtSignal()

    def __init__(self, jcfg, parent=None):
        flags = Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
        self.above = bool(jcfg['mini'].get('alwaysOnTop'))
        if self.above: flags |= Qt.WindowType.WindowStaysOnTopHint
        super().__init__(None, flags)
        self.setWindowTitle(TITLE); self.setStyleSheet('MiniWindow { background: transparent; }'); self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground); self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.resize(460, 190); self.setMinimumSize(380, 160); self._drag = False
        c = theme.active_colors(jcfg)   # 2.8.3: the chosen theme, not always the Jarvis cyan
        root = QHBoxLayout(self); root.setContentsMargins(14, 12, 14, 10); root.setSpacing(12)
        left = QVBoxLayout(); self.orb = OrbWidget(104, jcfg['orb']['style'], jcfg['a11y'].get('reducedMotion')); self.orb.set_accent(c['accent']); left.addWidget(self.orb, 0, Qt.AlignmentFlag.AlignHCenter)
        self.state = QLabel('IDLE'); self.state.setObjectName('state'); self.state.setAlignment(Qt.AlignmentFlag.AlignCenter); left.addWidget(self.state)
        self.mic_dot = QLabel('● MIC LIVE'); self.mic_dot.setAlignment(Qt.AlignmentFlag.AlignCenter); self.mic_dot.setStyleSheet(f'color: {c["bad"]}; font-weight: 600; font-size: 11px;'); self.mic_dot.setVisible(False); left.addWidget(self.mic_dot); left.addStretch(1); root.addLayout(left)
        right = QVBoxLayout(); right.setSpacing(6)
        self.view = QTextBrowser(); self.view.setFrameShape(QTextBrowser.Shape.NoFrame); self.view.setOpenLinks(False)
        self.view.setStyleSheet(f'QTextBrowser {{ background: transparent; border: none; color: {c["text"]}; font-size: 13px; }}'); right.addWidget(self.view, 1)
        row = QHBoxLayout(); row.setSpacing(6)
        self.b_mic = IconButton('mic', 'Microphone (push-to-talk / listening)', self, True); self.b_spk = IconButton('speaker', 'Mute AIME\'s voice (captions turn on automatically)', self, True)
        self.b_stop = IconButton('stop', 'Stop talking now (Esc)', self)
        self.b_set = IconButton('gear', 'Open AIME settings', self); self.b_quit = IconButton('power', 'Quit AIME', self); self.b_hide = IconButton('close', 'Hide this mini window', self)
        for b in (self.b_mic, self.b_stop, self.b_spk, self.b_set): row.addWidget(b)
        row.addStretch(1); row.addWidget(self.b_hide); row.addWidget(self.b_quit); right.addLayout(row); root.addLayout(right, 1)
        self.b_mic.toggled.connect(self.micToggled); self.b_spk.toggled.connect(self.muteToggled); self.b_set.clicked.connect(self.settingsClicked); self.b_stop.clicked.connect(self.stopClicked)
        self.b_quit.clicked.connect(self.quitClicked); self.b_hide.clicked.connect(self.hide)
        self.lines = []; self.apply_colors(c); self.high = bool(jcfg['a11y'].get('highContrast'))

    def apply_colors(self, c):
        '''Live theme change: border, icon buttons, orb, transcript and the AIME name all follow the theme.'''
        self.c = dict(c); self.accent = QColor(c['accent']); self.panel = QColor(c['bg']); self.panel.setAlpha(238); self.high = getattr(self, 'high', False)
        self.orb.set_accent(c['accent'])
        for b in (self.b_mic, self.b_spk, self.b_stop, self.b_set, self.b_quit, self.b_hide): b.set_accent(c['accent'], c['bad'])
        self.mic_dot.setStyleSheet(f'color: {c["bad"]}; font-weight: 600; font-size: 11px;')
        self.view.setStyleSheet(f'QTextBrowser {{ background: transparent; border: none; color: {c["text"]}; font-size: 13px; }}')
        if self.lines: self._redraw()
        self.update()

    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); r = self.rect().adjusted(1, 1, -1, -1)
        p.setBrush(self.panel); p.setPen(QPen(self.accent if self.high else QColor(self.accent.red(), self.accent.green(), self.accent.blue(), 120), 2 if self.high else 1.2)); p.drawRoundedRect(r, 14, 14)

    # ---- content
    def set_mic_live(self, on): self.mic_dot.setVisible(bool(on))

    def set_state(self, s): self.orb.set_state(s); self.state.setText(s.upper())

    def add_line(self, who, text, replace_last=False):
        tag = 'AIME' if who == 'aime' else 'YOU'
        if replace_last and self.lines and self.lines[-1][0] == who: self.lines[-1] = (who, tag, text)
        else: self.lines.append((who, tag, text))
        self.lines = self.lines[-12:]; self._redraw()

    def _redraw(self):
        dim = self.c.get('dim', '#9aa7a4')
        item = lambda who, tag, text: f'<span style="color:{self.c["accent"] if who == "aime" else dim}">{tag}&nbsp;›</span> {text.replace("<", "&lt;")}'
        self.view.setHtml('<br>'.join(item(*ln) for ln in self.lines))
        bar = self.view.verticalScrollBar(); bar.setValue(bar.maximum())

    # ---- window behaviour
    def showEvent(self, e):
        super().showEvent(e)
        if self.above: self._pin(True)

    def _pin(self, on):
        # KWin maps the surface after showEvent, so pin through a script that stays loaded, then re-assert a few times as a fallback.
        kwin.pin_above(TITLE, on)
        if on:
            for ms in (250, 900, 2500): QTimer.singleShot(ms, lambda: self.above and self.isVisible() and kwin.keep_above(TITLE, True))

    def set_always_on_top(self, on):
        """Applies live. On Wayland, KWin decides stacking (Qt's hint is ignored there and changing it re-creates the window), so only X11 touches the Qt flag."""
        self.above = bool(on)
        if not kwin.available():
            vis = self.isVisible(); self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, self.above)
            if vis: self.show()
        self._pin(self.above)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            if self.state.text() == 'SPEAKING': self.stopClicked.emit()       # Esc first silences AIME, a second Esc hides the window
            else: self.hide()
        else: super().keyPressEvent(e)

    def closeEvent(self, e): self.closed.emit(); super().closeEvent(e)

    def hideEvent(self, e): super().hideEvent(e); self.closed.emit()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.windowHandle(): self.windowHandle().startSystemMove()   # works on Wayland and X11
        super().mousePressEvent(e)
