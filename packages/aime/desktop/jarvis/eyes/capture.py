"""Screenshots, only ever on request. The picture lives in a private folder (0700, files 0600) and is deleted right after it has been described unless "keep screenshots" is on.
Backends, first one found: spectacle (KDE), grim (wlroots), gnome-screenshot, ImageMagick import (X11). Region choice is done by AIME's own picker, so it works with all of them."""
import os, shutil, subprocess, sys, time, uuid
from . import data_dir

MAX_SIDE = 1568                                                       # larger pictures only slow a small vision model down


def shots_dir():
    if os.environ.get('FLATPAK_ID'):                                  # the screenshot tool runs on the host: use the folder both sides see
        from ..kwin import shared_dir
        return shared_dir('eyes')
    d = os.path.join(data_dir(), 'eyes'); os.makedirs(d, mode=0o700, exist_ok=True); return d


def backend():
    if os.environ.get('AIME_EYES_FAKE_IMAGE'): return 'test-image'
    for t in ('spectacle', 'grim', 'gnome-screenshot', 'import'):
        if shutil.which(t) and (t != 'import' or os.environ.get('DISPLAY')): return t
    return ''


def _wait(path, secs):
    t = time.time()
    while time.time() - t < secs:
        if os.path.exists(path) and os.path.getsize(path) > 0: time.sleep(0.15); return True
        time.sleep(0.1)
    return False


def _env():
    e = dict(os.environ)
    if e.get('QT_QPA_PLATFORM') == 'offscreen': e.pop('QT_QPA_PLATFORM')       # test runs: the screenshot tool must talk to the real desktop
    return e


def grab(active=False):
    """Capture the whole desktop (or the active window). Returns a file path in the private folder, or raises RuntimeError with a plain-language reason."""
    out = os.path.join(shots_dir(), f'shot-{uuid.uuid4().hex[:8]}.png'); b = backend()
    if b == 'test-image': shutil.copyfile(os.environ['AIME_EYES_FAKE_IMAGE'], out)
    elif b == 'spectacle': subprocess.run(['spectacle', '-b', '-n', '-a' if active else '-f', '-o', out], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30, env=_env())
    elif b == 'grim': subprocess.run(['grim', out], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30, env=_env())
    elif b == 'gnome-screenshot': subprocess.run(['gnome-screenshot'] + (['-w'] if active else []) + ['-f', out], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30, env=_env())
    elif b == 'import': subprocess.run(['import', '-window', 'root', out], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30, env=_env())
    else: raise RuntimeError('no screenshot tool found (install spectacle, grim or gnome-screenshot)')
    if not _wait(out, 5): raise RuntimeError(f'the screenshot tool ({b}) did not produce a picture; the desktop may have refused the capture')
    os.chmod(out, 0o600); return out


def parse_region(s):
    try:
        x, y, w, h = [int(v) for v in str(s).split(',')]
        return (x, y, w, h) if w > 8 and h > 8 else None
    except Exception: return None


def prepare(path, region=None):
    """Crop to the region (x,y,w,h in screenshot pixels) and shrink to MAX_SIDE. Rewrites the file in place."""
    from PyQt6.QtGui import QImage
    from PyQt6.QtCore import Qt, QRect
    im = QImage(path)
    if im.isNull(): raise RuntimeError('the screenshot could not be read')
    if region:
        r = QRect(*region).intersected(im.rect())
        if r.width() > 8 and r.height() > 8: im = im.copy(r)
    if max(im.width(), im.height()) > MAX_SIDE: im = im.scaled(MAX_SIDE, MAX_SIDE, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    im.save(path, 'PNG'); os.chmod(path, 0o600); return path


def wipe(path):
    try: os.remove(path)
    except OSError: pass
