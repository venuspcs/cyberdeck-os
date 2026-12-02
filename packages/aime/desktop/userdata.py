"""User data that must survive an upgrade.

1.0.5 kept jobs beside the home directory even when XDG_DATA_HOME pointed
somewhere else, and a Flatpak update can hide that folder. 1.0.6 keeps
memory, chat history, and jobs under the user data directory.
"""
from __future__ import annotations
import json, os, shutil

LEGACY_FILES = ('memory.md', 'gui-state.json', 'memory-history.json')


def data_dir():
    override = os.environ.get('AIME_DATA_DIR')
    if override:
        return override
    base = os.environ.get('XDG_DATA_HOME') or os.path.join(os.path.expanduser('~'), '.local', 'share')
    return os.path.join(base, 'aime')


def legacy_data_dir(home=None):
    """Where 1.0.5 stored jobs, and where memory lived when XDG was unset."""
    home = home or os.path.expanduser('~')
    return os.path.join(home, '.local', 'share', 'aime')


def memory_file(dest=None):
    return os.path.join(dest or data_dir(), 'memory.md')


def state_file(dest=None):
    return os.path.join(dest or data_dir(), 'gui-state.json')


def history_file(dest=None):
    return os.path.join(dest or data_dir(), 'memory-history.json')


def jobs_dir(dest=None):
    return os.path.join(dest or data_dir(), 'jobs')


def _same(a, b):
    try:
        return os.path.realpath(a) == os.path.realpath(b)
    except OSError:
        return False


def _copy_file(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)
    try:
        os.chmod(dst, 0o600)
    except OSError:
        pass


def migrate_legacy(dest=None, home=None, extra_sources=None):
    """Copy 1.0.5 memory, chats, and jobs into the user data dir. Never overwrites."""
    if os.environ.get('AIME_NO_MIGRATE') == '1':
        return False
    dest = dest or data_dir()
    sources = []
    legacy = legacy_data_dir(home)
    if legacy and not _same(legacy, dest):
        sources.append(legacy)
    for extra in extra_sources or []:
        if extra and not _same(extra, dest) and extra not in sources:
            sources.append(extra)
    copied = False
    os.makedirs(dest, exist_ok=True)
    for src_root in sources:
        if not os.path.isdir(src_root):
            continue
        for name in LEGACY_FILES:
            src = os.path.join(src_root, name)
            dst = os.path.join(dest, name)
            if os.path.isfile(src) and not os.path.isfile(dst):
                _copy_file(src, dst)
                copied = True
        src_jobs = os.path.join(src_root, 'jobs')
        if os.path.isdir(src_jobs) and not _same(src_jobs, jobs_dir(dest)):
            os.makedirs(jobs_dir(dest), exist_ok=True)
            try:
                os.chmod(jobs_dir(dest), 0o700)
            except OSError:
                pass
            for name in os.listdir(src_jobs):
                if not name.endswith('.json'):
                    continue
                src = os.path.join(src_jobs, name)
                dst = os.path.join(jobs_dir(dest), name)
                if os.path.isfile(src) and not os.path.isfile(dst):
                    _copy_file(src, dst)
                    copied = True
    _seed_history(dest)
    return copied


def questions_from_turns(turns):
    out = []
    for turn in turns or []:
        if not isinstance(turn, dict) or turn.get('role') != 'user':
            continue
        text = str(turn.get('text') or '').strip().split('\n')[0][:90]
        if text:
            out.append(text)
    return out[-25:]


def _seed_history(dest):
    """A 1.0.5 chat transcript becomes the Memory list when no history file exists yet."""
    dest_hist = history_file(dest)
    if os.path.isfile(dest_hist):
        return
    state_path = state_file(dest)
    try:
        with open(state_path) as fh:
            state = json.load(fh)
    except (OSError, ValueError):
        return
    items = questions_from_turns(state.get('turns') if isinstance(state, dict) else None)
    if items:
        save_history(items, dest)


def load_history(dest=None):
    path = history_file(dest)
    try:
        with open(path) as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    return [str(item) for item in data if str(item).strip()]


def save_history(items, dest=None):
    path = history_file(dest)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as fh:
        json.dump(list(items), fh)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def delete_history_item(items, index):
    return [item for i, item in enumerate(items or []) if i != index]


def merge_questions(saved, live):
    out = [str(item) for item in (saved or []) if str(item).strip()]
    for item in live or []:
        text = str(item or '').strip()
        if text and text not in out[-25:]:
            out.append(text)
    return out[-25:]
