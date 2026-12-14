"""Glowing dot-matrix 3D orb. States: idle, thinking, speaking, listening. Drawn with QPainter (no GL, no extra deps).
The animation timer only runs while the widget is visible and not minimised; reduced-motion draws a static orb."""
import math, sys, time, random
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from idle_poll import orb_should_animate
from PyQt6.QtCore import QPointF, QRectF, QTimer, Qt
from PyQt6.QtGui import QBrush, QColor, QPainter, QPen, QPixmap, QRadialGradient
from PyQt6.QtWidgets import QWidget
try: from . import theme
except ImportError: from jarvis import theme

STATES = ('idle', 'thinking', 'speaking', 'listening')
BASE = theme.ORB_CYAN   # the Jarvis cyan; other themes derive their colors from the accent (set_accent)
AMBER = theme.AMBER


def fib_sphere(n):
    pts = []; ga = math.pi * (3 - math.sqrt(5))
    for i in range(n):
        y = 1 - 2 * (i + 0.5) / n; r = math.sqrt(max(0.0, 1 - y * y)); th = ga * i
        pts.append((math.cos(th) * r, y, math.sin(th) * r, math.asin(y), th))
    return pts


class OrbWidget(QWidget):
    def __init__(self, size=150, style='dots', reduced=False, parent=None):
        super().__init__(parent)
        self.state = 'idle'; self.level = None; self.style = style; self.reduced = reduced
        self._side = size; self.setMinimumSize(size, size); self.setSizePolicy(self.sizePolicy().Policy.Preferred, self.sizePolicy().Policy.Preferred)
        self.base, self.sweep = theme.orb_palette(theme.current()['accent'])
        self.t0 = time.monotonic(); self.pts = fib_sphere(520); self._lvl = 0.0; self._glow = {}
        self.timer = QTimer(self); self.timer.setInterval(42); self.timer.timeout.connect(self._tick)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, False)
        self.setAccessibleName('AIME status orb'); self.setAccessibleDescription('Animated orb showing whether AIME is idle, thinking, speaking or listening')

    def sizeHint(self): return self.minimumSize()

    # ---- control
    def set_state(self, s):
        if s not in STATES or s == self.state: return
        self.state = s; self.setToolTip(f'AIME: {s}'); self._sync_timer(); self.update()

    def set_level(self, x): self.level = None if x is None else max(0.0, min(1.0, x))
    def set_accent(self, accent):
        '''Live theme change: the orb takes the theme's accent.'''
        self.base, self.sweep = theme.orb_palette(accent); self._glow.clear(); self.update()

    def set_style(self, s): self.style = s; self.update()
    def set_side(self, px): self._side = px; self.setMinimumSize(px, px); self.updateGeometry(); self.update()

    def set_reduced(self, on):
        self.reduced = on; self._sync_timer(); self.update()

    # ---- timer only while it can be seen
    def _sync_timer(self):
        if orb_should_animate(self.state, self.reduced, self.isVisible(), self.window().isMinimized()):
            if not self.timer.isActive(): self.timer.start()
        else: self.timer.stop()

    def showEvent(self, e): super().showEvent(e); self._sync_timer()
    def hideEvent(self, e): super().hideEvent(e); self.timer.stop()

    def _tick(self):
        if not self.isVisible() or self.window().isMinimized(): self.timer.stop(); return
        self.update()

    # ---- drawing
    def _glow_pix(self, side, rgb, k):
        key = (side, rgb, round(k, 1))
        pm = self._glow.get(key)
        if pm is None:
            pm = QPixmap(side, side); pm.fill(Qt.GlobalColor.transparent); p = QPainter(pm)
            g = QRadialGradient(side / 2, side / 2, side / 2); g.setColorAt(0.0, QColor(*rgb, int(70 * k))); g.setColorAt(0.55, QColor(*rgb, int(26 * k))); g.setColorAt(1.0, QColor(*rgb, 0))
            p.setPen(Qt.PenStyle.NoPen); p.setBrush(QBrush(g)); p.drawEllipse(0, 0, side, side); p.end()
            if len(self._glow) > 24: self._glow.clear()
            self._glow[key] = pm
        return pm

    def paintEvent(self, ev):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = min(self.width(), self.height()); cx, cy = self.width() / 2, self.height() / 2
        t = 0.0 if self.reduced else time.monotonic() - self.t0; st = self.state
        rgb = self.base[st]; R = side * 0.36
        # level for speaking: external audio level if given, else a soft synthetic envelope
        if st == 'speaking': tgt = self.level if self.level is not None else 0.45 + 0.4 * math.sin(t * 6.1) * math.sin(t * 2.3 + 1)
        elif st == 'listening': tgt = 0.25 + 0.2 * math.sin(t * 3.0)
        else: tgt = 0.0
        self._lvl += (tgt - self._lvl) * 0.35; lvl = max(0.0, self._lvl)
        gk = {'idle': 0.7, 'thinking': 1.1, 'speaking': 1.0 + lvl, 'listening': 0.9}[st]
        pm = self._glow_pix(int(side), rgb, gk); p.drawPixmap(int(cx - side / 2), int(cy - side / 2), pm)
        spin = {'idle': 0.30, 'thinking': 1.15, 'speaking': 0.55, 'listening': 0.15}[st]
        ang = t * spin; tilt = 0.42 + 0.05 * math.sin(t * 0.5)
        ca, sa, ct, stl = math.cos(ang), math.sin(ang), math.cos(tilt), math.sin(tilt)
        breathe = 1 + (0.025 * math.sin(t * 1.6) if st == 'idle' else -0.07 * (0.5 + 0.5 * math.sin(t * 2.2)) if st == 'listening' else 0.0)
        if self.style == 'rings': self._rings(p, cx, cy, R * breathe, rgb, st, t, ca, sa, ct, stl, lvl)
        else: self._dots(p, cx, cy, R * breathe, rgb, st, t, ca, sa, ct, stl, lvl)
        if st == 'listening':   # ripples travelling outwards
            p.setBrush(Qt.BrushStyle.NoBrush)
            for k in range(3):
                ph = ((t * 0.55 + k / 3) % 1.0); a = int(150 * (1 - ph)); p.setPen(QPen(QColor(*rgb, a), 1.5)); rr = R * (1.05 + 0.5 * ph); p.drawEllipse(QPointF(cx, cy), rr, rr)
        p.end()

    def _col_size(self, z, extra, rgb, scale):
        d = (z + 1) / 2; a = int(max(0, min(255, (45 + 210 * d ** 1.6) * extra))); sz = (0.8 + 1.9 * d) * scale
        return QColor(*rgb, a), sz

    def _dots(self, p, cx, cy, R, rgb, st, t, ca, sa, ct, stl, lvl):
        scale = max(0.7, R / 55.0); p.setPen(Qt.PenStyle.NoPen)
        back, front = [], []
        for (x, y, z, lat, lon) in self.pts:
            x1 = x * ca + z * sa; z1 = -x * sa + z * ca               # spin around Y
            y2 = y * ct - z1 * stl; z2 = y * stl + z1 * ct            # tilt
            r = 1.0; extra = 1.0; c = rgb
            if st == 'speaking': r += lvl * 0.16 * math.sin(lon * 5 + t * 9 + lat * 3)
            elif st == 'thinking':
                band = math.sin(lat * 4 - t * 3.6); extra = 0.75 + 0.55 * max(0.0, band) ; 
                if band > 0.93: c = self.sweep; extra = 1.4
            elif st == 'listening': r += 0.02 * math.sin(lat * 6 - t * 4)
            elif st == 'idle': extra = 0.8 + 0.2 * math.sin(lon * 2 + t * 0.9)
            (front if z2 >= 0 else back).append((x1 * r, y2 * r, z2, extra, c))
        for grp in (back, front):
            for (x, y, z, extra, c) in grp:
                col, sz = self._col_size(z, extra, c, scale); p.setBrush(col); p.drawEllipse(QPointF(cx + x * R, cy - y * R), sz, sz)

    def _rings(self, p, cx, cy, R, rgb, st, t, ca, sa, ct, stl, lvl):
        p.setBrush(Qt.BrushStyle.NoBrush); rings = 11
        for i in range(rings):
            lat = -math.pi / 2 + math.pi * (i + 1) / (rings + 1); y = math.sin(lat); rr = math.cos(lat)
            pulse = 1 + (lvl * 0.14 * math.sin(i * 0.9 + t * 9) if st == 'speaking' else 0.0)
            a = 90 + (110 if st == 'thinking' and math.sin(lat * 4 - t * 3.6) > 0.5 else 0)
            p.setPen(QPen(QColor(*rgb, a), 1.2)); pts = []
            for k in range(0, 41):
                th = k / 40 * 2 * math.pi; x = math.cos(th) * rr * pulse; z = math.sin(th) * rr * pulse
                x1 = x * ca + z * sa; z1 = -x * sa + z * ca; y2 = y * ct - z1 * stl
                pts.append(QPointF(cx + x1 * R, cy - y2 * R))
            for a_, b_ in zip(pts, pts[1:]): p.drawLine(a_, b_)
