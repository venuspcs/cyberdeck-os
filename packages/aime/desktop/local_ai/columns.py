"""Drag-to-resize columns for the Local AI tables. Widths are saved in the config folder."""
from __future__ import annotations

import base64
import json
import os

# Stretch is the column that fills leftover space. Widths are the starting size of the others.
SPECS = {
    'models.installed': {'stretch': 1, 'widths': {0: 44}},
    'models.database': {'stretch': 1, 'widths': {0: 44, 2: 120, 3: 96, 4: 110, 5: 180, 6: 140}},
    'tools.installed': {'stretch': 1, 'widths': {0: 44, 2: 240}},
    'tools.catalog': {'stretch': 2, 'widths': {0: 140, 1: 220, 3: 160, 4: 200, 5: 200}},
}


def columns_path():
    base = os.environ.get('AIME_CONFIG_DIR') or os.path.join(
        os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'aime')
    return os.path.join(base, 'local-ai-columns.json')


def load_column_states(path=None):
    try:
        data = json.load(open(path or columns_path()))
    except (OSError, ValueError, TypeError):
        return {}
    return data if isinstance(data, dict) else {}


def save_column_state(key, blob, path=None):
    dest = path or columns_path()
    data = load_column_states(dest)
    data[key] = base64.b64encode(blob).decode('ascii')
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as handle:
        json.dump(data, handle)
    os.chmod(dest, 0o600)


def apply_columns(table, key):
    """Interactive columns, one stretching column, saved widths, double-click to fit."""
    from PyQt6.QtWidgets import QHeaderView
    spec = SPECS[key]
    header = table.horizontalHeader()
    stretch = spec['stretch']
    header.setStretchLastSection(False)
    header.setMinimumSectionSize(28)
    for index in range(table.columnCount()):
        if index == stretch:
            header.setSectionResizeMode(index, QHeaderView.ResizeMode.Stretch)
        else:
            header.setSectionResizeMode(index, QHeaderView.ResizeMode.Interactive)
            width = spec['widths'].get(index)
            if width:
                header.resizeSection(index, width)
    saved = load_column_states().get(key)
    if isinstance(saved, str) and saved:
        try:
            header.restoreState(base64.b64decode(saved))
        except (OSError, ValueError):
            pass
        if 0 <= stretch < table.columnCount():
            header.setSectionResizeMode(stretch, QHeaderView.ResizeMode.Stretch)
    if getattr(table, '_aime_columns', None) == key:
        return
    table._aime_columns = key

    def persist(*_args):
        try:
            save_column_state(key, bytes(header.saveState()))
        except (OSError, TypeError, ValueError):
            pass

    def autofit(index):
        header.setSectionResizeMode(index, QHeaderView.ResizeMode.Interactive)
        table.resizeColumnToContents(index)
        if index == stretch:
            header.setSectionResizeMode(index, QHeaderView.ResizeMode.Stretch)

    def connect_later():
        try:
            header.sectionResized.connect(persist)
            header.sectionHandleDoubleClicked.connect(autofit)
        except RuntimeError:
            pass
    from PyQt6.QtCore import QTimer
    QTimer.singleShot(0, connect_later)
