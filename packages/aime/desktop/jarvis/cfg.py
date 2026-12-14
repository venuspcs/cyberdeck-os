"""JARVIS settings live under the "jarvis" key of ~/.config/aime/config.json (read-modify-write, mode 0600). The daemon ignores them."""
import copy, json, os

CONFIG = os.path.join(os.environ.get('AIME_CONFIG_DIR') or os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'aime'), 'config.json')
DEFAULTS = {
    'enabled': True,                                    # 1.0.8: Jarvis starts on. A saved enabled:false stays off.
    'features': {'theme': True, 'orb': True, 'mini': True, 'captions': True, 'voice': False, 'wake': False, 'vision': False, 'control': False},
    'themeName': 'Jarvis',
    'customThemes': {},
    'orb': {'style': 'dots', 'size': 150},              # style: dots | rings
    'mini': {'alwaysOnTop': False, 'visible': False},   # always-on-top is OFF by default (focus-stealing bug)
    'captions': {'enabled': False, 'autoWhenMuted': True, 'size': 22, 'position': 'bottom-center', 'contrast': 'normal'},
    'voice': {'muted': False, 'voice': '', 'speed': 1.0, 'volume': 0.8, 'pttHotkey': 'Meta+Space', 'textHotkey': 'Ctrl+Alt+T', 'micDevice': 'default', 'micGain': 'auto', 'bargeIn': False, 'pushToTalk': True, 'sttModel': 'base.en', 'wakeEngine': 'whisper', 'wakeThreshold': 0.6,
              'wakeWord': False, 'wakePhrase': 'AIME', 'wakeSpelling': 'amy'},   # AIME is pronounced "Amy" (/ˈeɪmi/)
    'vision': {'model': '', 'region': 'full', 'keep': False, 'ollama': '', 'minFreeGB': 0, 'maxTokens': 400, 'timeoutSec': 180, 'hotkey': 'Meta+E', 'voicePhrase': 'activate eyes'},
    'control': {'approval': 'every-action'},            # mouse/keyboard control is OFF unless features.control is on; every action is approved first
    'a11y': {'highContrast': False, 'reducedMotion': False},
}


def _merge(base, over):
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        out[k] = _merge(out[k], v) if isinstance(out.get(k), dict) and isinstance(v, dict) else v
    return out


def read_all():
    if not os.path.exists(CONFIG): return {}
    with open(CONFIG) as f: return json.load(f)


OLD_PTT = 'Ctrl+Alt+Space'          # previous default (two-handed); moved once to the new one-hand default


def load():
    j = _merge(DEFAULTS, read_all().get('jarvis'))
    if j['voice'].get('pttHotkey') == OLD_PTT and not j['voice'].get('pttDefaultV2'):
        j['voice']['pttHotkey'] = DEFAULTS['voice']['pttHotkey']; j['voice']['pttDefaultV2'] = True
        if read_all().get('jarvis'): save(j)
    return j


def save(j):
    c = read_all(); c['jarvis'] = j
    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    fd = os.open(CONFIG, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as f: json.dump(c, f, indent=2)
    os.chmod(CONFIG, 0o600)


def set_path(j, path, value):
    d = j
    keys = path.split('.')
    for k in keys[:-1]: d = d.setdefault(k, {})
    d[keys[-1]] = value
    save(j)
