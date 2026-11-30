"""Point AIME at whatever the user just installed. Piper stays the default voice."""
from __future__ import annotations
import json, os

def _cfg_path():
    return os.path.join(os.environ.get('AIME_CONFIG_DIR') or os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.join(os.path.expanduser('~'), '.config'), 'aime'), 'config.json')

def _read():
    path = _cfg_path()
    try:
        with open(path) as f:
            c = json.load(f)
        return c if isinstance(c, dict) else {}
    except (OSError, ValueError):
        return {}

def _write(c):
    path = _cfg_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as f:
        json.dump(c, f, indent=2)
    os.chmod(path, 0o600)

def wire_installed(installed, log=None):
    """Update ~/.config/aime/config.json so AIME can use the new tools. Does not enable Voicebox as the default TTS."""
    c = _read()
    tools = c.setdefault('localAi', {})
    tools.setdefault('tts', 'piper')  # always default to Piper
    model = None
    for rec in installed.values() if isinstance(installed, dict) else installed:
        kind = rec.get('kind')
        if kind == 'ollama-model' and rec.get('model'):
            model = rec['model']
            # Do not override a project model; only set a default if the user is still on auto or empty.
            dm = c.get('defaultModel') or {}
            if dm.get('provider') in (None, 'auto') or dm.get('model') in (None, 'auto'):
                c['defaultModel'] = {'provider': 'ollama', 'model': rec['model']}
        elif kind == 'voicebox':
            tools['voicebox'] = {'url': rec.get('url') or 'http://127.0.0.1:17493'}
        elif kind == 'yue2':
            tools['yue2'] = {'mcp': 'http://127.0.0.1:8791/mcp', 'app': rec.get('path')}
        elif kind == 'hermes':
            tools['hermes'] = {'wrapper': rec.get('path'), 'ollama': rec.get('ollama') or 'http://127.0.0.1:11434/v1'}
        elif kind == 'cline':
            tools['cline'] = {'base': rec.get('base') or 'http://127.0.0.1:11434', 'model': rec.get('model') or model}
        elif kind == 'freevideo':
            tools['freevideo'] = {'app': rec.get('path'), 'h3': False}
    if model:
        tools['ollamaModel'] = model
        if tools.get('cline') and not tools['cline'].get('model'):
            tools['cline']['model'] = model
    _write(c)
    if log:
        log('AIME is now configured to use the tools you installed. Speech still uses Piper unless you switch it in Settings.')
    return c.get('localAi')
