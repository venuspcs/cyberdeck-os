# AIME 2.8.3: every built-in theme and a custom theme apply everywhere (headers, orb, mini window, icons, type box, captions), live
import os, sys, copy, re
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__)); DESK = os.path.join(HERE, '..', 'desktop'); sys.path.insert(0, DESK)
from PyQt6.QtWidgets import QApplication, QWidget
from PyQt6.QtGui import QColor
app = QApplication.instance() or QApplication([])
from jarvis import theme, cfg
from jarvis.mini import MiniWindow
from jarvis.icons import IconButton
from jarvis.orb import OrbWidget
from jarvis.textbox import TextBox
from jarvis.captions import CaptionOverlay
import disclose

CYAN_LEFTOVERS = ['#00ffcc', '#134039', '#7dffe6', '#0b1115', '#d3efe9', '0, 255, 204', '#7ea39b', '#06090b']
# 1. no themed source file hard-codes the Jarvis colors any more (theme.py owns them)
for f in ('disclose.py', 'jarvis/mini.py', 'jarvis/textbox.py', 'jarvis/icons.py', 'jarvis/captions.py', 'jarvis/orb.py', 'jarvis/eyes/ui.py', 'jarvis/runtime.py'):
    src = open(os.path.join(DESK, f)).read()
    for bad in CYAN_LEFTOVERS: assert bad not in src, '%s still hard-codes %s' % (f, bad)

def jcfg(name, custom=None, high=False):
    j = copy.deepcopy(cfg.DEFAULTS); j['themeName'] = name; j['a11y']['highContrast'] = high
    if custom: j['customThemes'] = custom
    return j

custom = {}
theme.store_custom_theme({'customThemes': custom}, 'Plum', {'bg': '#10001a', 'panel': '#1a0a26', 'line': '#5a2a7a', 'text': '#f0d9ff', 'accent': '#d070ff', 'accent_dk': '#9040c0', 'focus': '#e8b0ff'})
custom = {'Plum': {'colors': {'bg': '#10001a', 'panel': '#1a0a26', 'line': '#5a2a7a', 'text': '#f0d9ff', 'dim': '#a080c0', 'accent': '#d070ff', 'accent_dk': '#9040c0', 'focus': '#e8b0ff'}}}
names = ['Jarvis'] + list(theme.PRESETS) + ['Plum']
assert 'Cyberdeck Amber' in names and 'Red Light' in names
seen_accents = {}
for name in names:
    j = jcfg(name, custom); c = theme.active_colors(j); theme.set_current(c)
    want = (theme.PRESETS[name]['colors'] if name in theme.PRESETS else custom[name]['colors'] if name in custom else theme.COLORS['normal'])['accent']
    assert c['accent'] == want, (name, c['accent'], want); seen_accents[name] = c['accent']
    # the app stylesheet
    css = theme.stylesheet(False, theme.theme_spec(j)); assert c['accent'] in css and c['panel'] in css and c['line'] in css, name
    # collapsible section headers
    hs = disclose.header_style(c)
    for k in ('accent', 'panel', 'line', 'text', 'focus'): assert c[k] in hs, (name, k)
    h = disclose.DisclosureHeader('Look', lambda: None); assert c['accent'] in h.styleSheet() and c['panel'] in h.styleSheet(), name
    # orb
    o = OrbWidget(80); o.set_accent(c['accent'])
    assert o.base['speaking'] == theme.rgb(c['accent']) or name == 'Jarvis', name
    if name != 'Jarvis':
        assert o.base != theme.ORB_CYAN, name
        ar = theme.rgb(c['accent']); d = lambda p, q: sum((x - y) ** 2 for x, y in zip(p, q)) ** 0.5
        assert d(o.base['idle'], ar) < d(o.base['idle'], theme.ORB_CYAN['idle']) or d(ar, theme.ORB_CYAN['idle']) < 90, name
    # icon buttons
    b = IconButton('mic', 'x'); assert b.accent == QColor(c['accent']), name
    # mini window: border, buttons, orb, AIME name text
    m = MiniWindow(j)
    assert m.accent == QColor(c['accent']) and m.orb.base == o.base and m.b_set.accent == QColor(c['accent']), name
    m.add_line('aime', 'hello'); m.add_line('you', 'hi'); html = m.view.toHtml().lower()
    if name != 'Jarvis': assert '#00ffcc' not in html, name
    assert c['accent'].lower() in html, (name, 'AIME name text uses the accent')
    # type box and captions
    tb = TextBox(); assert c['accent'] in tb.styleSheet() and c['bg'] in tb.styleSheet(), name
    cap = CaptionOverlay(j); assert c['accent'] in cap.label.styleSheet(), name
    # live change: the same objects switch when the theme changes
    nxt = 'Red Light' if name != 'Red Light' else 'Cyberdeck Amber'; c2 = theme.active_colors(jcfg(nxt, custom))
    h.restyle(c2); m.apply_colors(c2); tb.apply_colors(c2); o.set_accent(c2['accent'])
    assert c2['accent'] in h.styleSheet() and (c['accent'] not in h.styleSheet() or c['accent'] == c2['accent'])
    assert m.accent == QColor(c2['accent']) and m.b_mic.accent == QColor(c2['accent']) and c2['accent'] in tb.styleSheet() and c2['accent'].lower() in m.view.toHtml().lower()
assert len(set(seen_accents.values())) >= 8, seen_accents

# high contrast keeps working
hc = theme.active_colors(jcfg('Cyberdeck Amber', high=True)); assert hc['accent'] == theme.PRESETS['Cyberdeck Amber']['colors']['accent']
assert theme.active_colors(jcfg('Jarvis', high=True))['accent'] == theme.COLORS['high']['accent']
# a custom theme with a missing color still falls back to the Jarvis value (never crashes)
partial = jcfg('Mini', {'Mini': {'colors': {'bg': '#001122', 'accent': '#ff00aa'}}}); cp = theme.active_colors(partial); assert cp['accent'] == '#ff00aa' and cp['text'] == theme.COLORS['normal']['text']

# Runtime.restyle_live updates everything that already exists
import jarvis.runtime as R
class Stub:
    def __init__(s, j): s.j = j; s.mini = MiniWindow(j); s.textbox = TextBox(); s.captions = CaptionOverlay(j); s.shell = None
    def orbs(s): return [s.mini.orb]
j = jcfg('Red Light'); st = Stub(j); hdr = disclose.DisclosureHeader('JARVIS Mode', lambda: None); btn = IconButton('gear', 'g')
R.Runtime.restyle_live(st, theme.active_colors(j)); rl = theme.PRESETS['Red Light']['colors']['accent']
assert rl in hdr.styleSheet() and btn.accent == QColor(rl) and st.mini.accent == QColor(rl) and rl in st.textbox.styleSheet() and rl in st.captions.label.styleSheet() and st.mini.orb.base['speaking'] == theme.rgb(rl)
print('aime_283_theme_test ok')
