"""Saved heights for the Local AI page. No widgets, so tests can load it on their own."""
from __future__ import annotations

import json
import os

SECTION_FALLBACK = [200, 180, 220, 280, 140]


def layout_file():
    base = os.environ.get('AIME_CONFIG_DIR') or os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'aime')
    return os.path.join(base, 'local-ai-layout.json')


def save_section_sizes(sizes):
    path = layout_file()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as handle:
        json.dump({'sections': [int(size) for size in sizes]}, handle)
    os.chmod(path, 0o600)


def load_section_sizes(count=5, fallback=None):
    fallback = list(fallback or SECTION_FALLBACK)
    try:
        data = json.load(open(layout_file()))
        sizes = data.get('sections') or []
        if len(sizes) == count and all(isinstance(size, int) and size >= 40 for size in sizes):
            return sizes
    except (OSError, ValueError, TypeError):
        pass
    return fallback
