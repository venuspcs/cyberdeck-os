"""JARVIS look: near-black surfaces, cyan accents, pixel/monospace headings (VT323, SIL OFL, bundled), clean sans body text.

A saved custom theme can replace the colors and the heading font. Jarvis itself stays the default.
"""
import os, re
from PyQt6.QtGui import QFont, QFontDatabase

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIRS = [os.path.join(HERE, '..', '..', 'assets', 'fonts'), os.path.join(HERE, '..', '..', '..', 'assets', 'fonts')]
HEAD = 'VT323'
BODY = '"Noto Sans", "Cantarell", "Inter", "DejaVu Sans", "Noto Color Emoji", "Symbola", sans-serif'

from themecolors import COLORS, set_current, current   # 2.8.3: shared with plain widgets; see themecolors.py
_loaded = False

# 2.0 built-in presets. Shown in Settings next to Jarvis; a preset is never overwritten by a saved theme.
def _p(bg, panel, panel2, line, text, dim, accent, accent_dk, warn='#ffb000', bad='#ff5c6c', sel_fg=None, focus=None):
    return {'colors': dict(bg=bg, panel=panel, panel2=panel2, line=line, text=text, dim=dim, accent=accent, accent_dk=accent_dk,
                           warn=warn, bad=bad, sel_fg=sel_fg or bg, focus=focus or accent)}
PRESETS = {
    'Cyberdeck Amber': _p('#0d0800', '#160e02', '#1f1404', '#4a3205', '#ffd9a0', '#b08850', '#ffb000', '#c47f00'),
    'Night Ops':       _p('#020604', '#06100a', '#0a170e', '#173a22', '#b8f5c8', '#5f9a70', '#39ff6a', '#1f9e42'),
    'Navy':            _p('#050b1a', '#0a1428', '#0f1c36', '#24406e', '#dce6f5', '#8798b8', '#ffd24a', '#c9a227', sel_fg='#050b1a'),
    'Terminal Green':  _p('#000000', '#030a03', '#061206', '#0f3d0f', '#33ff33', '#1f9f1f', '#33ff33', '#1fb31f'),
    'Daylight':        _p('#f6f7f9', '#ffffff', '#eceff3', '#c5ccd6', '#1b2330', '#5a6576', '#0b62d6', '#084aa3', warn='#a35d00', bad='#c62828', sel_fg='#ffffff', focus='#0b62d6'),
    'High Contrast':   {'colors': dict(COLORS['high'])},
    'Red Light':       _p('#000000', '#0a0000', '#140000', '#3d0000', '#ff4d4d', '#a33030', '#ff2a2a', '#a00000', warn='#ff6a00', bad='#ff0000'),
    'Camo':            _p('#1b1f14', '#252a1b', '#2e3422', '#4b5536', '#e3e0c8', '#a3a184', '#9fb35a', '#6f7f3a', warn='#d9a441', bad='#c0553a'),
}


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


_COLOR = re.compile(r'^#[0-9a-fA-F]{3}([0-9a-fA-F]{3})?$')


def _color(value):
    text = str(value or '').strip()
    return text if _COLOR.match(text) else ''


def _font_family(text, fallback):
    raw = str(text or '').strip()
    if not raw:
        return fallback
    cleaned = re.sub(r'[^A-Za-z0-9 ,"_-]', '', raw)[:80].strip()
    return cleaned or fallback


def colors(high=False, custom=None):
    base = dict(COLORS['high' if high else 'normal'])
    extra = custom.get('colors') if isinstance(custom, dict) else None
    if not isinstance(extra, dict):
        return base
    for key, val in extra.items():
        painted = _color(val)
        if key in base and painted:
            base[key] = painted
    return base


# 2.8.3: the colors in use right now. Every themed widget (collapsible headers, orb, mini window, icon buttons, type box, captions)
# reads these instead of hard-coding the Jarvis cyan, so any built-in or custom theme applies everywhere.
DEFAULT_ACCENT = COLORS['normal']['accent']


def active_colors(j):
    """The colors for this jarvis config: the chosen theme (built-in or custom), high contrast, or the Jarvis default."""
    spec = theme_spec(j)
    use = bool((j or {}).get('features', {}).get('theme', True)) or spec is not None
    high = bool(((j or {}).get('a11y') or {}).get('highContrast'))
    return colors(high, spec) if use else colors(high)


def rgb(hexcolor):
    h = _color(hexcolor).lstrip('#') or '00ffcc'
    if len(h) == 3: h = ''.join(ch * 2 for ch in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    return tuple(int(round(x + (y - x) * t)) for x, y in zip(a, b))


ORB_CYAN = {'idle': (0, 225, 190), 'thinking': (40, 230, 255), 'speaking': (0, 255, 214), 'listening': (140, 255, 235)}
AMBER = (255, 176, 0)


def orb_palette(accent):
    """Orb colors per state, derived from the theme accent. The Jarvis cyan keeps its original hand-tuned colors."""
    a = rgb(accent)
    if a == rgb(DEFAULT_ACCENT): return dict(ORB_CYAN), AMBER
    base = {'idle': mix(a, (0, 0, 0), 0.12), 'thinking': mix(a, (255, 255, 255), 0.18), 'speaking': a, 'listening': mix(a, (255, 255, 255), 0.5)}
    near = sum((x - y) ** 2 for x, y in zip(a, AMBER)) ** 0.5 < 130
    return base, (mix(a, (255, 255, 255), 0.75) if near else AMBER)


def theme_spec(j):
    """The saved custom theme, or None when Jarvis (the built-in look) is selected."""
    name = str((j or {}).get('themeName') or 'Jarvis')
    if name == 'Jarvis':
        return None
    if name in PRESETS:
        return PRESETS[name]
    saved = ((j or {}).get('customThemes') or {}).get(name)
    if not isinstance(saved, dict):
        return None
    return saved


def store_custom_theme(j, name, colors_in, head_font='', body_font='', text_px=0):
    """Remember a named theme on the jarvis config object. Jarvis cannot be overwritten."""
    title = str(name or '').strip()
    if not title or title.lower() == 'jarvis' or title in PRESETS:
        raise ValueError('choose a name other than Jarvis')
    picked = {}
    for key, val in (colors_in or {}).items():
        painted = _color(val)
        if key in COLORS['normal'] and painted:
            picked[key] = painted
    if 'bg' not in picked or 'accent' not in picked:
        raise ValueError('a theme needs a background and an accent color')
    spec = {
        'colors': picked,
        'headFont': _font_family(head_font, HEAD),
        'bodyFont': _font_family(body_font, 'Noto Sans'),
    }
    try:
        size = int(text_px or 0)
    except (TypeError, ValueError):
        size = 0
    if size:
        spec['textPx'] = max(12, min(28, size))
    j.setdefault('customThemes', {})[title] = spec
    j['themeName'] = title
    return spec


def arrow_files(color):
    # Two tiny SVG triangles in the accent colour, written once per colour to the cache folder.
    import tempfile
    base = os.path.join(os.environ.get('XDG_CACHE_HOME') or tempfile.gettempdir(), 'aime-arrows')
    os.makedirs(base, exist_ok=True)
    tag = color.lstrip('#')
    out = {}
    for name, pts in (('up', '1,9 6,3 11,9'), ('down', '1,3 6,9 11,3')):
        path = os.path.join(base, f'{name}-{tag}.svg')
        if not os.path.exists(path):
            with open(path, 'w') as f:
                f.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12"><polygon points="{pts}" fill="{color}"/></svg>')
        out[name] = path
    return out


def stylesheet(high=False, custom=None):
    c = colors(high, custom); bw = 2 if high else 1
    try:
        arrows = arrow_files(c['accent'])
    except OSError:
        arrows = {}
    spin = ''
    if arrows:
        spin = f'''
QAbstractSpinBox {{ padding-right: 22px; }}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{ subcontrol-origin: border; width: 20px; background: {c['panel2']}; border-left: {bw}px solid {c['line']}; }}
QAbstractSpinBox::up-button {{ subcontrol-position: top right; border-top-right-radius: 6px; }}
QAbstractSpinBox::down-button {{ subcontrol-position: bottom right; border-bottom-right-radius: 6px; }}
QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover {{ background: {c['accent_dk']}; }}
QAbstractSpinBox::up-arrow {{ image: url({arrows['up']}); width: 10px; height: 10px; }}
QAbstractSpinBox::down-arrow {{ image: url({arrows['down']}); width: 10px; height: 10px; }}
'''
    head = _font_family(custom.get('headFont'), HEAD) if isinstance(custom, dict) else HEAD
    body = _font_family(custom.get('bodyFont'), BODY) if isinstance(custom, dict) and custom.get('bodyFont') else BODY
    text_rule = ''
    if isinstance(custom, dict) and custom.get('textPx'):
        text_rule = f'font-size: {int(custom["textPx"])}px;'
    return f"""
* {{ font-family: {body}; {text_rule} }}
QWidget {{ background: {c['bg']}; color: {c['text']}; selection-background-color: {c['accent']}; selection-color: {c['sel_fg']}; }}
QMainWindow, QDialog {{ background: {c['bg']}; }}
QLabel {{ background: transparent; }}
QWidget#side {{ background: {c['panel']}; border-right: {bw}px solid {c['line']}; }}
OrbWidget, IconButton {{ background: transparent; }}
QLabel#h1 {{ font-family: '{head}', monospace; font-size: 34px; color: {c['accent']}; letter-spacing: 3px; }}
QLabel#h2 {{ font-family: '{head}', monospace; font-size: 24px; color: {c['accent']}; letter-spacing: 2px; }}
QLabel#dim {{ color: {c['dim']}; }}
QLabel#state {{ font-family: '{head}', monospace; font-size: 22px; color: {c['accent']}; letter-spacing: 2px; }}
QGroupBox {{ background: {c['panel']}; border: {bw}px solid {c['line']}; border-radius: 8px; margin-top: 16px; padding: 12px 10px 8px 10px; }}
QGroupBox {{ font-family: '{head}', monospace; font-size: 22px; letter-spacing: 2px; color: {c['accent']}; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 6px; color: {c['accent']}; background: {c['bg']}; }}
QGroupBox QWidget {{ font-family: {body}; font-size: 13px; letter-spacing: 0px; }}
QGroupBox QGroupBox {{ font-family: '{head}', monospace; font-size: 22px; letter-spacing: 2px; }}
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
QListWidget#nav {{ background: transparent; border: none; font-family: '{head}', monospace; font-size: 24px; letter-spacing: 2px; outline: none; }}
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
QWidget#sectionGrip {{ background: {c['line']}; border-top: 1px solid {c['accent']}; }}
""" + spin
