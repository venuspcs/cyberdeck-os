"""Extra pages that exist only in the JARVIS two-pane window: Models and Memory."""
import os
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import (QCheckBox, QHBoxLayout, QHeaderView, QLabel, QListWidget, QMessageBox, QPlainTextEdit,
                             QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)
from .theme import wrap_label
from local_ai.manage import plan_model_removal
from sectionresize import VerticalSection
from userdata import (delete_history_item, load_history, memory_file, merge_questions, migrate_legacy,
                      questions_from_turns, save_history)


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
        super().__init__(); self.main = main; self._rows = []; v = QVBoxLayout(self)
        h = QLabel('MODELS'); h.setObjectName('h2'); v.addWidget(h)
        self.t = QTableWidget(0, 5); self.t.setHorizontalHeaderLabels(['', 'Model', 'Where', 'Size', 'Good for']); self.t.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers); self.t.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows); self.t.verticalHeader().hide(); self.t.setAlternatingRowColors(True)
        self.models_section = VerticalSection('jarvis.models', self.t, 320, label='Models'); v.addWidget(self.models_section)
        self.remove_b = QPushButton('Uninstall selected…'); self.remove_b.clicked.connect(self.uninstall_selected); v.addWidget(self.remove_b)
        d = wrap_label('The router (auto) picks per task and always checks free RAM first; before every job you see the plan and can Go, Download a suggestion, Exclude a model, or STOP. There is no fixed size cap unless you set one under Settings. Uninstall asks before it removes a model.')
        v.addWidget(d)

    def refresh(self):
        ms = [m for m in (self.main.models or []) if '-aime:' not in m.get('model', '')]
        self._rows = ms
        if self.t.rowCount() == len(ms) and all((self.t.item(i, 1) and self.t.item(i, 1).text()) == m.get('model') for i, m in enumerate(ms)): return
        self.t.setRowCount(len(ms))
        for i, m in enumerate(ms):
            raw = m.get('sizeGB')
            if raw in (None, ''):
                n = m.get('size')
                raw = round(n / 1e9, 1) if isinstance(n, (int, float)) and n > 1000 else n
            size = '' if raw in (None, '') else (f'{raw} GB' if not isinstance(raw, str) else raw)
            where = m.get('provider', '') if not str(m.get('provider', '')).startswith('peer:') else m['provider']
            box = QCheckBox(); box.setAccessibleName('Select ' + str(m.get('model') or '')); self.t.setCellWidget(i, 0, box)
            for c, val in enumerate((m.get('model', ''), where, size, caps(m.get('model', ''))), start=1): self.t.setItem(i, c, QTableWidgetItem(str(val)))

    def _selected(self):
        picked = []
        for i, model in enumerate(self._rows):
            box = self.t.cellWidget(i, 0)
            if isinstance(box, QCheckBox) and box.isChecked():
                picked.append(model)
        return picked

    def uninstall_selected(self):
        picked = self._selected()
        if not picked:
            QMessageBox.information(self, 'AIME', 'Select one or more models first. Nothing is removed on its own.')
            return
        plan = plan_model_removal(picked, False)
        if plan.get('ok'):
            return
        names = ', '.join(m.get('model') or '' for m in picked)
        if QMessageBox.question(self, 'AIME', f'Uninstall {names}? This runs ollama rm, or deletes a GGUF file that lives in the AIME data folder. Nothing is deleted until you confirm.') != QMessageBox.StandardButton.Yes:
            return
        plan = plan_model_removal(picked, True)
        if not plan.get('ok') or not plan.get('remove'):
            QMessageBox.information(self, 'AIME', plan.get('error') or 'Nothing on this computer was selected.')
            return
        import aime_gui
        errors = []
        for name in plan['remove']:
            try:
                aime_gui.http('POST', '/api/models/remove', {'model': name, 'confirm': True}, timeout=20)
            except Exception as exc:
                errors.append(f'{name}: {exc}')
        if errors:
            QMessageBox.warning(self, 'AIME', '\n'.join(errors)[:500])
        if hasattr(self.main, 'poll'):
            self.main.poll()


class MemoryPage(QWidget):
    def __init__(self, main):
        super().__init__(); self.main = main; self._items = []; v = QVBoxLayout(self)
        h = QLabel('MEMORY'); h.setObjectName('h2'); v.addWidget(h)
        d = wrap_label('Notes stay in the user data folder, outside the app install, so an upgrade does not wipe them. Saved notes are added to every chat on this computer. Save to update them. Clear the box and save, or delete the file, and the next message no longer includes them. Nothing here is sent off this computer.', 'dim'); v.addWidget(d)
        row = QHBoxLayout(); self.notes = QPlainTextEdit(); self.notes.setPlaceholderText('Things AIME should remember (conventions, preferences, project facts)…')
        self.notes_section = VerticalSection('jarvis.memory_notes', self.notes, 280, label='Memory notes'); row.addWidget(self.notes_section, 3)
        side = QVBoxLayout(); l = QLabel('RECENT QUESTIONS'); l.setObjectName('dim'); side.addWidget(l); self.recent = QListWidget()
        self.questions_section = VerticalSection('jarvis.memory_questions', self.recent, 280, label='Recent questions'); side.addWidget(self.questions_section, 1); row.addLayout(side, 2); v.addLayout(row, 1)
        b = QHBoxLayout(); self.save_b = QPushButton('Save notes'); self.delete_b = QPushButton('Delete selected'); self.clear_b = QPushButton('Clear all history'); self.state = QLabel(''); self.state.setObjectName('dim')
        b.addWidget(self.save_b); b.addWidget(self.delete_b); b.addWidget(self.clear_b); b.addWidget(self.state, 1); v.addLayout(b)
        self.save_b.clicked.connect(self.save); self.delete_b.clicked.connect(self.delete_selected); self.clear_b.clicked.connect(self.clear_all); self.load()

    def load(self):
        migrate_legacy()
        try: self.notes.setPlainText(open(memory_file()).read())
        except OSError: pass
        self._items = load_history()
        self._show()

    def save(self):
        path = memory_file()
        os.makedirs(os.path.dirname(path), exist_ok=True); fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w') as f: f.write(self.notes.toPlainText())
        self.state.setText('saved'); QTimer.singleShot(2500, lambda: self.state.setText(''))

    def _show(self):
        shown = list(reversed(self._items))
        if [self.recent.item(i).text() for i in range(self.recent.count())] != shown:
            self.recent.clear(); self.recent.addItems(shown)

    def refresh(self):
        live = questions_from_turns(getattr(self.main, 'turns', []))
        merged = merge_questions(self._items, live)
        if merged != self._items:
            self._items = merged
            save_history(self._items)
        self._show()

    def delete_selected(self):
        row = self.recent.currentRow()
        if row < 0:
            QMessageBox.information(self, 'AIME', 'Select a question first.')
            return
        # The list is newest-first. The file is oldest-first.
        index = len(self._items) - 1 - row
        text = self._items[index] if 0 <= index < len(self._items) else ''
        if QMessageBox.question(self, 'AIME', f'Delete this question?\n\n{text}') != QMessageBox.StandardButton.Yes:
            return
        self._items = delete_history_item(self._items, index)
        save_history(self._items)
        self._drop_turn(text)
        self._show()

    def clear_all(self):
        if QMessageBox.question(self, 'AIME', 'Clear all chat history on this computer? Saved notes stay.') != QMessageBox.StandardButton.Yes:
            return
        self._items = []
        save_history(self._items)
        if hasattr(self.main, 'turns'):
            self.main.turns.clear()
            if hasattr(self.main, 'save'):
                self.main.save()
            if hasattr(self.main, 'render'):
                self.main.render()
        self._show()

    def _drop_turn(self, text):
        turns = getattr(self.main, 'turns', None)
        if not isinstance(turns, list):
            return
        for i in range(len(turns) - 1, -1, -1):
            turn = turns[i]
            if not isinstance(turn, dict) or turn.get('role') != 'user':
                continue
            if str(turn.get('text') or '').strip().split('\n')[0][:90] == text:
                del turns[i]
                break
        if hasattr(self.main, 'save'):
            self.main.save()
        if hasattr(self.main, 'render'):
            self.main.render()
