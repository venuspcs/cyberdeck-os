"""Eyes and hands (optional, off by default): on-request screenshots described by a small local vision model, and opt-in mouse/keyboard control with per-action approval."""
import os


def data_dir():
    d = os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.join(os.path.expanduser('~'), '.local', 'share'), 'aime')
    os.makedirs(d, mode=0o700, exist_ok=True)
    return d
