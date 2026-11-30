"""KDE scale is applied only when Qt has not already been given one. No display required."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'desktop'))
from scale import format_factor, kde_scale, scale_env, scale_from_dpi, xft_dpi_from_resources

fails = 0
def ok(c, m):
    global fails
    print(('ok   ' if c else 'FAIL ') + m); fails += 0 if c else 1

ok(scale_from_dpi(144) == 1.5, '150% is Xft.dpi 144')
ok(scale_from_dpi(96) is None, '100% does not force a factor')
ok(xft_dpi_from_resources('Xft.dpi:\t144\nXft.antialias:\t1\n') == 144, 'xrdb Xft.dpi line')
screens, factor = kde_scale('[KScreen]\nScaleFactor=1.5\nScreenScaleFactors=DP-1=1.5;\n')
ok(factor == 1.5 and screens == 'DP-1=1.5', 'kdeglobals scale')
ok(kde_scale('[KScreen]\nScaleFactor=1\n')[1] is None, '100% in kdeglobals is left alone')

base = {}
ok(scale_env(base, 'x11', 144) == {'QT_SCREEN_SCALE_FACTORS': '1.5'}, 'X11 uses Xft.dpi')
ok(scale_env({'QT_SCALE_FACTOR': '1'}, 'x11', 144) == {}, 'an existing QT_SCALE_FACTOR is kept')
ok(scale_env({'QT_SCREEN_SCALE_FACTORS': '2'}, 'x11', 144) == {}, 'an existing per-screen factor is kept')
ok(scale_env({'QT_FONT_DPI': '144'}, 'x11', 144) == {}, 'an existing QT_FONT_DPI is kept')
ok('QT_AUTO_SCREEN_SCALE_FACTOR' not in scale_env(base, 'x11', 144), 'QT_AUTO_SCREEN_SCALE_FACTOR is not set')
ok(scale_env(base, 'x11', None, '[KScreen]\nScaleFactor=1.25\n') == {'QT_SCREEN_SCALE_FACTORS': '1.25'}, 'kdeglobals is the X11 fallback')
wayland = scale_env({'WAYLAND_DISPLAY': 'wayland-0'}, 'wayland', 144, '[KScreen]\nScaleFactor=1.5\n')
ok(wayland == {'QT_QPA_PLATFORM': 'wayland;xcb'}, 'Wayland uses the compositor scale, not a second factor')
ok(scale_env({'QT_QPA_PLATFORM': 'offscreen'}, 'x11', 144) == {}, 'offscreen tests are unchanged')
ok(format_factor(1.5) == '1.5', 'factor text')
sys.exit(1 if fails else 0)
