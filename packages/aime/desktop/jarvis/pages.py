"""Extra pages that exist only in the JARVIS two-pane window: Models and Memory."""
import json, os
from PyQt6.QtCore import QTimer
from .theme import wrap_label
from PyQt6.QtWidgets import QHBoxLayout, QHeaderView, QLabel, QListWidget, QPlainTextEdit, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget

MEMORY = os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.join(os.path.expanduser('~'), '.local', 'share'), 'aime', 'memory.md')


def caps(name):
    n = name.lower(); out = []
    if any(k in n for k in ('coder', 'code', 'deepseek', 'devstral')): out.append('code')
    if any(k in n for k in ('embed', 'nomic', 'bge')): out.append('embeddings')
    elif any(k in n for k in ('vl', 'llava', 'vision', 'moondream', 'minicpm-v', 'gemma3')): out.append('vision')
    if any(k in n for k in ('r1', 'qwq', 'reason', 'think', 'gpt-oss')): out.append('reasoning')
    if not out or 'code' not in out and 'embeddings' not in out: out.insert(0, 'chat')
    return ', '.join(out)


class ModelsPage(QWidget):
    def __init__(self, main):
        super().__init__(); self.main = main; v = QVBoxLayout(self)
        h = QLabel('MODELS'); h.setObjectName('h2'); v.addWidget(h)
        self.t = QTableWidget(0, 4); self.t.setHorizontalHeaderLabels(['Model', 'Where', 'Size', 'Good for']); self.t.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers); self.t.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows); self.t.verticalHeader().hide(); self.t.setAlternatingRowColors(True); v.addWidget(self.t, 1)
        d = wrap_label('The router (auto) picks per task and always checks free RAM first; before every job you see the plan and can Go, Download a suggestion, Exclude a model, or STOP. There is no fixed size cap unless you set one under Settings.')
        v.addWidget(d)

    def refresh(self):
        ms = [m for m in (self.main.models or []) if '-aime:' not in m.get('model', '')]
        if self.t.rowCount() == len(ms) and all(self.t.item(i, 0).text() == m.get('model') for i, m in enumerate(ms)): return
        self.t.setRowCount(len(ms))
        for i, m in enumerate(ms):
            raw = m.get('sizeGB')
            if raw in (None, ''):
                n = m.get('size')
                raw = round(n / 1e9, 1) if isinstance(n, (int, float)) and n > 1000 else n
            size = '' if raw in (None, '') else (f'{raw} GB' if not isinstance(raw, str) else raw)
            where = m.get('provider', '') if not str(m.get('provider', '')).startswith('peer:') else m['provider']
            for c, val in enumerate((m.get('model', ''), where, size, caps(m.get('model', '')))): self.t.setItem(i, c, QTableWidgetItem(str(val)))


class MemoryPage(QWidget):
    def __init__(self, main):
        super().__init__(); self.main = main; v = QVBoxLayout(self)
        h = QLabel('MEMORY'); h.setObjectName('h2'); v.addWidget(h)
        d = wrap_label('Notes about you and your projects that stay on this machine (a plain file). Paste a note into chat when you want AIME to use it; nothing here is sent anywhere.', 'dim'); v.addWidget(d)
        row = QHBoxLayout(); self.notes = QPlainTextEdit(); self.notes.setPlaceholderText('Things AIME should remember (conventions, preferences, project facts)…'); row.addWidget(self.notes, 3)
        side = QVBoxLayout(); l = QLabel('RECENT QUESTIONS'); l.setObjectName('dim'); side.addWidget(l); self.recent = QListWidget(); side.addWidget(self.recent, 1); row.addLayout(side, 2); v.addLayout(row, 1)
        b = QHBoxLayout(); self.save_b = QPushButton('Save notes'); self.state = QLabel(''); self.state.setObjectName('dim'); b.addWidget(self.save_b); b.addWidget(self.state, 1); v.addLayout(b)
        self.save_b.clicked.connect(self.save); self.load()

    def load(self):
        try: self.notes.setPlainText(open(MEMORY).read())
        except OSError: pass

    def save(self):
        os.makedirs(os.path.dirname(MEMORY), exist_ok=True); fd = os.open(MEMORY, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w') as f: f.write(self.notes.toPlainText())
        self.state.setText('saved'); QTimer.singleShot(2500, lambda: self.state.setText(''))

    def refresh(self):
        qs = [t['text'].strip().split('\n')[0][:90] for t in self.main.turns if t['role'] == 'user'][-25:][::-1]
        if [self.recent.item(i).text() for i in range(self.recent.count())] != qs: self.recent.clear(); self.recent.addItems(qs)
