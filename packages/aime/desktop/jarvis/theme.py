"""JARVIS look: near-black surfaces, cyan accents, pixel/monospace headings (VT323, SIL OFL, bundled), clean sans body text."""
import os
from PyQt6.QtGui import QFont, QFontDatabase

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIRS = [os.path.join(HERE, '..', '..', 'assets', 'fonts'), os.path.join(HERE, '..', '..', '..', 'assets', 'fonts')]
HEAD = 'VT323'
BODY = '"Noto Sans", "Cantarell", "Inter", "DejaVu Sans", "Noto Color Emoji", "Symbola", sans-serif'

COLORS = {   # normal / high contrast
    'normal': dict(bg='#06090b', panel='#0b1115', panel2='#0f171c', line='#134039', text='#d3efe9', dim='#7ea39b', accent='#00ffcc', accent_dk='#00a98a', warn='#ffb000', bad='#ff5c6c', sel_fg='#00130f', focus='#7dffe6'),
    'high': dict(bg='#000000', panel='#000000', panel2='#0a0a0a', line='#ffffff', text='#ffffff', dim='#e0e0e0', accent='#00ffff', accent_dk='#00cccc', warn='#ffd400', bad='#ff6b6b', sel_fg='#000000', focus='#ffd400'),
}
_loaded = False


def load_fonts():
    global _loaded
    if _loaded: return
    for d in FONT_DIRS:
        p = os.path.join(d, 'VT323-Regular.ttf')
        if os.path.exists(p): QFontDatabase.addApplicationFont(p); break
    _loaded = True


def wrap_label(text, name=''):
    """Word-wrapped label whose width comes from the layout. (A wrapped QLabel's own size hint can balloon with some emoji/symbol fallback
    fonts and used to blow the whole window up to ~2900 px wide.)"""
    from PyQt6.QtWidgets import QLabel, QSizePolicy
    l = QLabel(text); l.setWordWrap(True); l.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
    if name: l.setObjectName(name)
    return l


def has_head_font(): return HEAD in QFontDatabase.families()


def head_font(px=28):
    f = QFont(HEAD); f.setPixelSize(px); f.setStyleHint(QFont.StyleHint.Monospace); return f


def colors(high=False): return COLORS['high' if high else 'normal']


def stylesheet(high=False):
    c = colors(high); bw = 2 if high else 1
    return f"""
* {{ font-family: {BODY}; }}
QWidget {{ background: {c['bg']}; color: {c['text']}; selection-background-color: {c['accent']}; selection-color: {c['sel_fg']}; }}
QMainWindow, QDialog {{ background: {c['bg']}; }}
QLabel {{ background: transparent; }}
QWidget#side {{ background: {c['panel']}; border-right: {bw}px solid {c['line']}; }}
OrbWidget, IconButton {{ background: transparent; }}
QLabel#h1 {{ font-family: '{HEAD}', monospace; font-size: 34px; color: {c['accent']}; letter-spacing: 3px; }}
QLabel#h2 {{ font-family: '{HEAD}', monospace; font-size: 24px; color: {c['accent']}; letter-spacing: 2px; }}
QLabel#dim {{ color: {c['dim']}; }}
QLabel#state {{ font-family: '{HEAD}', monospace; font-size: 22px; color: {c['accent']}; letter-spacing: 2px; }}
QGroupBox {{ background: {c['panel']}; border: {bw}px solid {c['line']}; border-radius: 8px; margin-top: 16px; padding: 12px 10px 8px 10px; }}
QGroupBox {{ font-family: '{HEAD}', monospace; font-size: 22px; letter-spacing: 2px; color: {c['accent']}; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 6px; color: {c['accent']}; background: {c['bg']}; }}
QGroupBox QWidget {{ font-family: {BODY}; font-size: 13px; letter-spacing: 0px; }}
QGroupBox QGroupBox {{ font-family: '{HEAD}', monospace; font-size: 22px; letter-spacing: 2px; }}
QPushButton, QToolButton {{ background: {c['panel2']}; color: {c['accent']}; border: {bw}px solid {c['line']}; border-radius: 6px; padding: 5px 12px; }}
QPushButton:hover, QToolButton:hover {{ border-color: {c['accent']}; background: {c['panel']}; }}
QPushButton:pressed {{ background: {c['accent_dk']}; color: {c['sel_fg']}; }}
QPushButton:disabled {{ color: {c['dim']}; border-color: {c['panel2']}; }}
QPushButton:checked {{ background: {c['accent_dk']}; color: {c['sel_fg']}; }}
QLineEdit, QPlainTextEdit, QTextBrowser, QTextEdit, QListWidget, QTableWidget, QSpinBox, QDoubleSpinBox, QKeySequenceEdit, QComboBox {{
  background: {c['panel']}; border: {bw}px solid {c['line']}; border-radius: 6px; padding: 4px 6px; }}
QComboBox QAbstractItemView {{ background: {c['panel']}; border: {bw}px solid {c['accent_dk']}; selection-background-color: {c['accent']}; selection-color: {c['sel_fg']}; }}
QComboBox::drop-down {{ border: none; width: 20px; }}
*:focus {{ border: 2px solid {c['focus']}; }}
QTextBrowser:focus, QPlainTextEdit:focus {{ border: 2px solid {c['focus']}; }}
QListWidget#nav {{ background: transparent; border: none; font-family: '{HEAD}', monospace; font-size: 24px; letter-spacing: 2px; outline: none; }}
QListWidget#nav::item {{ padding: 6px 12px; border-left: 3px solid transparent; color: {c['dim']}; }}
QListWidget#nav::item:hover {{ color: {c['text']}; }}
QListWidget#nav::item:selected {{ color: {c['accent']}; border-left: 3px solid {c['accent']}; background: {c['panel']}; }}
QListWidget#nav:focus {{ border: none; }}
QHeaderView::section {{ background: {c['panel2']}; color: {c['accent']}; border: none; border-bottom: {bw}px solid {c['line']}; padding: 4px; }}
QTableWidget {{ gridline-color: {c['panel2']}; alternate-background-color: {c['panel2']}; }}
QCheckBox {{ spacing: 8px; background: transparent; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: {bw}px solid {c['line']}; border-radius: 4px; background: {c['panel']}; }}
QCheckBox::indicator:checked {{ background: {c['accent']}; border-color: {c['accent']}; }}
QSlider::groove:horizontal {{ height: 4px; background: {c['line']}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {c['accent_dk']}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {c['accent']}; width: 14px; margin: -6px 0; border-radius: 7px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }} QScrollBar::handle:vertical {{ background: {c['line']}; border-radius: 5px; min-height: 24px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; }} QScrollBar::handle:horizontal {{ background: {c['line']}; border-radius: 5px; min-width: 24px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QStatusBar {{ background: {c['panel']}; color: {c['dim']}; border-top: {bw}px solid {c['line']}; }}
QMenu {{ background: {c['panel']}; border: {bw}px solid {c['line']}; }} QMenu::item:selected {{ background: {c['accent']}; color: {c['sel_fg']}; }}
QToolTip {{ background: {c['panel2']}; color: {c['text']}; border: 1px solid {c['accent_dk']}; }}
QSplitter::handle {{ background: {c['line']}; }}
"""
