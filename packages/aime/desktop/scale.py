"""Follow the KDE scale factor. Qt reads this only while the process starts, so a restart picks up a new setting.

Do not set QT_SCALE_FACTOR or QT_AUTO_SCREEN_SCALE_FACTOR. If the desktop already passed
QT_SCALE_FACTOR, QT_SCREEN_SCALE_FACTORS, or QT_FONT_DPI, leave them alone.
On X11, the factor comes from Xft.dpi (144 at 150%) or, if that is missing, from kdeglobals.
On Wayland, use the Wayland platform so KWin's own scale applies. Do not add a second factor.
"""
import os, re


def scale_from_dpi(dpi):
    try: dpi = float(dpi)
    except (TypeError, ValueError): return None
    if dpi < 50 or dpi > 1000: return None
    factor = dpi / 96.0
    if abs(factor - 1.0) < 0.04: return None
    return round(factor, 2)


def xft_dpi_from_resources(text):
    for line in (text or '').splitlines():
        m = re.match(r'^\s*Xft\.dpi\s*:\s*(\d+(?:\.\d+)?)\s*$', line, re.I)
        if m: return float(m.group(1))
    return None


def kde_scale(text):
    """(screen map for QT_SCREEN_SCALE_FACTORS or '', global factor or None) from kdeglobals."""
    section = ''
    screens, factor = '', None
    for line in (text or '').splitlines():
        s = line.strip()
        if s.startswith('[') and s.endswith(']'):
            section = s[1:-1]
            continue
        if section != 'KScreen' or '=' not in s or s.startswith('#'): continue
        key, val = (p.strip() for p in s.split('=', 1))
        if key == 'ScreenScaleFactors' and val:
            screens = val.strip().strip(';')
        elif key == 'ScaleFactor':
            try: factor = float(val)
            except ValueError: pass
    if factor is not None and abs(factor - 1.0) < 0.04: factor = None
    return screens, factor


def read_resource_manager():
    """Xft.dpi lives in the X server resource database. The X11 socket is enough; no extra file permission."""
    try:
        import ctypes
        x11 = ctypes.CDLL('libX11.so.6')
    except OSError:
        return ''
    x11.XOpenDisplay.restype = ctypes.c_void_p
    x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
    dpy = x11.XOpenDisplay(None)
    if not dpy: return ''
    try:
        x11.XDefaultRootWindow.restype = ctypes.c_ulong
        x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
        root = x11.XDefaultRootWindow(dpy)
        x11.XInternAtom.restype = ctypes.c_ulong
        x11.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
        atom = x11.XInternAtom(dpy, b'RESOURCE_MANAGER', False)
        actual_type = ctypes.c_ulong()
        actual_format = ctypes.c_int()
        nitems = ctypes.c_ulong()
        bytes_after = ctypes.c_ulong()
        prop = ctypes.c_void_p()
        x11.XGetWindowProperty.argtypes = [
            ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_long, ctypes.c_long,
            ctypes.c_int, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_int),
            ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_void_p)]
        x11.XGetWindowProperty.restype = ctypes.c_int
        status = x11.XGetWindowProperty(
            dpy, root, atom, 0, 100000, False, 0,
            ctypes.byref(actual_type), ctypes.byref(actual_format),
            ctypes.byref(nitems), ctypes.byref(bytes_after), ctypes.byref(prop))
        if status != 0 or not prop.value or not nitems.value: return ''
        raw = ctypes.string_at(prop.value, nitems.value)
        x11.XFree.argtypes = [ctypes.c_void_p]
        x11.XFree(prop)
        return raw.decode('latin1', 'replace')
    except Exception:
        return ''
    finally:
        x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
        x11.XCloseDisplay(dpy)


def read_kdeglobals(env):
    bases = []
    if env.get('XDG_CONFIG_HOME'): bases.append(os.path.join(env['XDG_CONFIG_HOME'], 'kdeglobals'))
    home = env.get('HOME') or os.path.expanduser('~')
    bases.append(os.path.join(home, '.config', 'kdeglobals'))
    for path in bases:
        try:
            with open(path) as f: return f.read()
        except OSError:
            continue
    return ''


def format_factor(factor):
    text = f'{factor:.2f}'.rstrip('0').rstrip('.')
    return text or '1'


def scale_env(env, session, xft_dpi=None, kde_text=''):
    """Env updates to apply before QApplication. Empty when Qt should be left alone."""
    if env.get('QT_QPA_PLATFORM') == 'offscreen': return {}
    out = {}
    session = (session or '').lower()
    if session == 'wayland' and env.get('WAYLAND_DISPLAY') and not env.get('QT_QPA_PLATFORM'):
        out['QT_QPA_PLATFORM'] = 'wayland;xcb'
    if session != 'x11': return out
    if env.get('QT_SCALE_FACTOR') or env.get('QT_SCREEN_SCALE_FACTORS') or env.get('QT_FONT_DPI'):
        return out
    factor = scale_from_dpi(xft_dpi)
    screens, kde_factor = kde_scale(kde_text)
    if factor:
        out['QT_SCREEN_SCALE_FACTORS'] = format_factor(factor)
    elif screens:
        out['QT_SCREEN_SCALE_FACTORS'] = screens
    elif kde_factor:
        out['QT_SCREEN_SCALE_FACTORS'] = format_factor(kde_factor)
    return out


def apply_desktop_scale(env=None):
    env = os.environ if env is None else env
    text = read_resource_manager()
    dpi = xft_dpi_from_resources(text)
    updates = scale_env(env, env.get('XDG_SESSION_TYPE'), dpi, read_kdeglobals(env))
    env.update(updates)
    return updates
