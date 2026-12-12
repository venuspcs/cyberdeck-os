"""AIME 2.0: Python side tests (no display needed)."""
import json, os, sys, tempfile, urllib.error
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'desktop'))

# Flathub search is POST with a JSON body; one failing source does not hide the rest
from local_ai import sources
calls = []
def fetch(url, body=None):
    calls.append((url, body))
    if 'modelcontextprotocol' in url: raise OSError('registry down')
    assert body is not None and body['query'], 'Flathub must be a POST body'
    return {'hits': [{'app_id': 'org.example.' + body['query'].replace(' ', ''), 'name': 'Demo ' + body['query'], 'summary': 's', 'license': 'MIT'}]}
tools = sources.search_catalogs(fetch)
assert len(tools) == len(sources.FLATHUB_TERMS), tools
assert all(b is not None for u, b in calls if 'flathub' in u)
try:
    sources.search_catalogs(lambda u, b=None: (_ for _ in ()).throw(OSError('offline')))
    raise AssertionError('should raise when every source fails')
except RuntimeError as e:
    assert 'offline' in str(e)

# update check retries with backoff, then reports offline
import updatecheck
n = {'c': 0}; slept = []
def opener(req, timeout=0):
    n['c'] += 1; raise urllib.error.URLError('down')
try:
    updatecheck.fetch_bytes('https://example.invalid', sleep=slept.append, opener=opener); raise AssertionError('no raise')
except updatecheck.Offline:
    pass
assert n['c'] == 3 and slept == [1.0, 3.0], (n, slept)
n['c'] = 0
def opener404(req, timeout=0):
    n['c'] += 1; raise urllib.error.HTTPError('u', 404, 'nf', {}, None)
try: updatecheck.fetch_bytes('https://example.invalid', sleep=slept.append, opener=opener404)
except updatecheck.Offline: pass
assert n['c'] == 1, 'a 404 is not retried'

# GPU from sysfs when nvidia-smi is missing
from local_ai import hardware
root = tempfile.mkdtemp()
def card(name, vendor, vram=None, driver=None):
    d = os.path.join(root, name, 'device'); os.makedirs(d)
    open(os.path.join(d, 'vendor'), 'w').write(vendor + '\n'); open(os.path.join(d, 'device'), 'w').write('0x2684\n')
    if vram: open(os.path.join(d, 'mem_info_vram_total'), 'w').write(str(vram))
    if driver:
        dd = os.path.join(root, 'drivers', driver); os.makedirs(dd, exist_ok=True); os.symlink(dd, os.path.join(d, 'driver'))
card('card0', '0x10de', driver='nvidia'); card('card1', '0x1002', vram=512 * 1024 * 1024, driver='amdgpu'); os.makedirs(os.path.join(root, 'card1-DP-1'))
g = hardware.sysfs_gpus(root)
assert [x['vendor'] for x in g] == ['NVIDIA', 'AMD'], g
assert 'nvidia-smi is missing' in g[0]['note']
assert g[1]['vram_mb'] == 512 and g[1]['integrated']

# theme presets exist, give full colour sets, and cannot be overwritten
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
try:
    from jarvis import theme
except ImportError as e:
    print('SKIP theme checks (no PyQt6 here):', e); theme = None
if theme:
    want = ['Cyberdeck Amber', 'Night Ops', 'Navy', 'Terminal Green', 'Daylight', 'High Contrast', 'Red Light', 'Camo']
    assert list(theme.PRESETS) == want
    for name in want:
        spec = theme.theme_spec({'themeName': name}); assert spec is theme.PRESETS[name]
        assert set(theme.colors(False, spec)) == set(theme.COLORS['normal'])
    try: theme.store_custom_theme({}, 'Navy', {'bg': '#000000', 'accent': '#ffffff'}); raise AssertionError('preset overwritten')
    except ValueError: pass
    css = theme.stylesheet(False, theme.PRESETS['Navy'])
    assert 'QAbstractSpinBox::up-arrow' in css and 'QAbstractSpinBox::down-arrow' in css
    from jarvis.runtime import ORDER
    keys = [k for k, _ in ORDER]; labels = [l for _, l in ORDER]
    assert keys[0] == 'chat' and labels[1:] == sorted(labels[1:]) and 'x' not in keys and 'bots' in keys
    import botspage
    assert botspage.compose_url('hi & bye').startswith('https://x.com/intent/post?text=hi%20%26%20bye')
    assert len(botspage.STARTERS) == 4
print('PASS aime 2.0 (python)')
