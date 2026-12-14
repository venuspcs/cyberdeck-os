"""2.8.3: the Jarvis default colors and the colors in use right now, with no Qt and no jarvis imports, so plain widgets
(like the collapsible section headers) can follow the theme without loading the JARVIS modules when JARVIS Mode is off."""

COLORS = {   # normal / high contrast
    'normal': dict(bg='#06090b', panel='#0b1115', panel2='#0f171c', line='#134039', text='#d3efe9', dim='#7ea39b', accent='#00ffcc', accent_dk='#00a98a', warn='#ffb000', bad='#ff5c6c', sel_fg='#00130f', focus='#7dffe6'),
    'high': dict(bg='#000000', panel='#000000', panel2='#0a0a0a', line='#ffffff', text='#ffffff', dim='#e0e0e0', accent='#00ffff', accent_dk='#00cccc', warn='#ffd400', bad='#ff6b6b', sel_fg='#000000', focus='#ffd400'),
}
_CURRENT = dict(COLORS['normal'])


def set_current(c):
    _CURRENT.clear(); _CURRENT.update(c)


def current():
    return dict(_CURRENT)
