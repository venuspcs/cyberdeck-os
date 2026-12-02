"""Settings tab: hardware summary and a pick-list of local AI tools."""
from __future__ import annotations
import os, shutil
from PyQt6.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QFileDialog, QGroupBox, QHBoxLayout,
                             QHeaderView, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QTableWidget,
                             QTableWidgetItem, QVBoxLayout, QWidget)
from .hardware import probe, summary
from .catalog import offerings, special_note
from .install import (already, append_install_log, find_container, install_log_path, install_selected,
                      listed_ollama_models, load_state, mark_tool)
from .wire import wire_installed

ACCEPT_ALL = 2
MOVE_CONFIRM = (
    'Move all Local AI models, tools, and caches to this folder? '
    'Ollama and AIME containers stop until the move finishes. '
    'Nothing is removed from the old folder until the new copy is checked.'
)
PODMAN_OFFER = 'Install Podman'


def row_checkbox(widget):
    if isinstance(widget, QCheckBox):
        return widget
    if widget is None:
        return None
    return widget.findChild(QCheckBox)


class LicenseDialog(QDialog):
    def __init__(self, parent, tool, remaining=None):
        super().__init__(parent)
        self.tool = tool
        self.remaining = list(remaining or [])
        self.setWindowTitle(f'License: {tool["name"]}')
        self.setMinimumWidth(640)
        self.setMinimumHeight(420)
        v = QVBoxLayout(self)
        v.addWidget(QLabel(f'<b>{tool["name"]}</b> — {tool["license"]}'))
        notes = []
        cur = special_note(tool)
        if cur:
            notes.append(f'{tool["name"]}: {cur}')
        for other in self.remaining:
            note = special_note(other)
            if note:
                notes.append(f'{other["name"]}: {note}')
        self.specials = QLabel('Special terms: ' + '\n'.join(notes) if notes else '')
        self.specials.setWordWrap(True)
        if notes:
            self.specials.setStyleSheet('font-weight: bold;')
            v.addWidget(self.specials)
        body = QPlainTextEdit()
        body.setReadOnly(True)
        body.setPlainText(tool.get('license_text') or tool['license'])
        v.addWidget(body, 1)
        buttons = QHBoxLayout()
        self.yes = QPushButton('Accept and install this one')
        self.yes.clicked.connect(self.accept)
        buttons.addWidget(self.yes)
        self.accept_all = None
        if self.remaining:
            self.accept_all = QPushButton('Accept All')
            self.accept_all.setDefault(True)
            self.accept_all.setAutoDefault(True)
            self.accept_all.clicked.connect(lambda: self.done(ACCEPT_ALL))
            buttons.addWidget(self.accept_all)
        self.no = QPushButton('Skip')
        self.no.clicked.connect(self.reject)
        buttons.addWidget(self.no)
        v.addLayout(buttons)


class InstallThread(QThread):
    line = pyqtSignal(str)
    finished_ok = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, tools, selected, accepted, model_for_cline=None, priv=None, helper=None):
        super().__init__()
        self.tools, self.selected, self.accepted = tools, selected, accepted
        self.model_for_cline = model_for_cline
        self.priv = priv
        self.helper = helper

    def run(self):
        try:
            def log(msg):
                self.line.emit(str(msg))
            done = install_selected(
                self.tools, self.selected, self.accepted, log=log,
                model_for_cline=self.model_for_cline, priv=self.priv, helper=self.helper)
            wire_installed(done, log=log)
            self.finished_ok.emit(done)
        except Exception as e:
            self.failed.emit(str(e).strip().splitlines()[0] if str(e).strip() else 'Install failed.')


class StorageThread(QThread):
    line = pyqtSignal(str)
    finished_ok = pyqtSignal()
    failed = pyqtSignal(str)

    def __init__(self, dest=None, resume=False):
        super().__init__()
        self.dest = dest
        self.resume = resume

    def run(self):
        from . import storage
        try:
            def log(msg):
                self.line.emit(str(msg))
            if self.resume:
                storage.resume(log=log)
            else:
                storage.migrate(self.dest, log=log)
            self.finished_ok.emit()
        except Exception as e:
            self.failed.emit(str(e).strip().splitlines()[0] if str(e).strip() else 'Storage move failed.')


class LocalAiPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.hw = None
        self.tools = []
        self.worker = None
        self.mover = None
        v = QVBoxLayout(self)
        v.addWidget(QLabel('<b>Local AI tools</b>'))
        intro = QLabel(
            'AIME looks at this machine, then lists free local tools that can run here. '
            'Nothing is downloaded until you tick it and accept the license. '
            'If several tools are ticked, Accept All on the license screen accepts the rest of them at once. '
            'Every service is bound to 127.0.0.1 only. AIME never gets passwordless root.'
        )
        intro.setWordWrap(True)
        v.addWidget(intro)
        store = QHBoxLayout()
        self.storage_label = QLabel('Storage: default folders')
        self.storage_label.setWordWrap(True)
        self.b_storage = QPushButton('Choose folder…')
        self.b_storage.clicked.connect(self.choose_storage)
        store.addWidget(self.storage_label, 1)
        store.addWidget(self.b_storage)
        v.addLayout(store)
        self.hw_label = QLabel('Looking at this machine…')
        self.hw_label.setWordWrap(True)
        v.addWidget(self.hw_label)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(['Install', 'Tool', 'What it does', 'Size', 'License', 'This machine'])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(True)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setStretchLastSection(True)
        v.addWidget(self.table, 2)
        row = QHBoxLayout()
        self.b_refresh = QPushButton('Refresh hardware')
        self.b_license = QPushButton('Read license of selected row')
        self.b_install = QPushButton('Install ticked tools…')
        self.b_find = QPushButton('Find models…')
        self.b_refresh.clicked.connect(self.refresh)
        self.b_license.clicked.connect(self.show_selected_license)
        self.b_install.clicked.connect(self.install_ticked)
        self.b_find.clicked.connect(self.find_models)
        row.addWidget(self.b_refresh)
        row.addWidget(self.b_license)
        row.addWidget(self.b_install)
        row.addWidget(self.b_find)
        row.addStretch(1)
        v.addLayout(row)
        db = QGroupBox('Model database')
        dv = QVBoxLayout(db)
        dv.addWidget(QLabel('Search the live Ollama library and Hugging Face GGUF models. The list is saved on this computer and still opens with no connection. Nothing is downloaded until you confirm.'))
        filters = QHBoxLayout()
        self.model_q = QLineEdit()
        self.model_q.setPlaceholderText('Search models, or leave blank to browse')
        self.model_task = QComboBox()
        self.model_task.addItems(['any', 'code', 'chat', 'reason', 'vision'])
        self.model_fit = QCheckBox('Only models that fit this machine')
        self.model_fit.setChecked(True)
        self.b_model_search = QPushButton('Search')
        self.b_model_search.clicked.connect(self.find_models)
        filters.addWidget(self.model_q, 1)
        filters.addWidget(self.model_task)
        filters.addWidget(self.model_fit)
        filters.addWidget(self.b_model_search)
        dv.addLayout(filters)
        self.model_note = QLabel('')
        self.model_note.setWordWrap(True)
        dv.addWidget(self.model_note)
        self.model_table = QTableWidget(0, 6)
        self.model_table.setHorizontalHeaderLabels(['Model', 'Source', 'Size', 'Quant', 'License', 'This machine'])
        self.model_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.model_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.model_table.verticalHeader().setVisible(False)
        self.model_table.setAlternatingRowColors(True)
        self.model_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.model_table.setMinimumHeight(160)
        dv.addWidget(self.model_table)
        self.b_model_pull = QPushButton('Download selected…')
        self.b_model_pull.clicked.connect(self.pull_selected_model)
        dv.addWidget(self.b_model_pull)
        self.model_rows = []
        v.addWidget(db)
        self.log_label = QLabel('Install log: ' + install_log_path())
        self.log_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.log_label.setWordWrap(True)
        v.addWidget(self.log_label)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(160)
        self.log.setPlaceholderText('Install progress will appear here.')
        v.addWidget(self.log)
        try:
            from .install import migrate_shadowed_host_config, migrate_shadowed_host_data
            migrate_shadowed_host_config(log=self._say)
            migrate_shadowed_host_data(log=self._say)
        except Exception as e:
            self._say('Could not copy the old host folder: ' + str(e)[:200])
        self.refresh()
        QTimer.singleShot(0, self._resume_storage)
        # Apply badges again once the page is on screen. The first pass can run
        # before the window is shown; this one uses the same installed.json and Ollama list.
        QTimer.singleShot(0, self.refresh)

    def _say(self, msg):
        append_install_log(msg)
        self.log.appendPlainText(msg)

    def _storage_free(self):
        from . import storage
        root = storage.configured_root()
        return storage.free_bytes(root or storage.tools_path())

    def _refresh_storage_label(self):
        from . import storage
        root = storage.configured_root()
        free = storage.format_bytes(self._storage_free())
        if root:
            self.storage_label.setText(f'Storage: {root}  ({free} free)')
        else:
            self.storage_label.setText(f'Storage: default folders  ({free} free)')
        self.log_label.setText('Install log: ' + install_log_path())

    def find_models(self):
        import urllib.parse
        import aime_gui
        q = self.model_q.text().strip()
        task = self.model_task.currentText()
        fit = '1' if self.model_fit.isChecked() else '0'
        try:
            res = aime_gui.http('GET', '/api/discover?q=%s&task=%s&fit=%s' % (
                urllib.parse.quote(q), urllib.parse.quote('' if task == 'any' else task), fit), timeout=12)
        except Exception as e:
            QMessageBox.warning(self, 'AIME', str(e)[:300])
            return
        rows = [r for r in (res or {}).get('rows') or [] if isinstance(r, dict)]
        self.model_rows = rows
        offline = bool((res or {}).get('offline'))
        self.model_note.setText('Showing the saved catalog. There is no connection right now.' if offline else 'Live results from the Ollama library and Hugging Face.')
        self.model_table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            mark = 'fits' if r.get('fit') else 'too big'
            vals = (r.get('model') or '', r.get('source') or '', '%s GB' % r.get('sizeGB'), r.get('quant') or '', r.get('license') or '', mark)
            for col, val in enumerate(vals):
                item = QTableWidgetItem(str(val))
                if col == 5 and not r.get('fit'):
                    item.setForeground(Qt.GlobalColor.darkRed)
                if r.get('why'):
                    item.setToolTip(str(r.get('why')))
                self.model_table.setItem(i, col, item)
        self.model_table.resizeRowsToContents()
        if not rows:
            self.model_note.setText('No models matched. The search also works from the saved catalog while offline.')

    def pull_selected_model(self):
        import aime_gui
        row_i = self.model_table.currentRow()
        if row_i < 0 or row_i >= len(self.model_rows):
            QMessageBox.information(self, 'AIME', 'Select a model first. Nothing is downloaded on its own.')
            return
        row = self.model_rows[row_i]
        if QMessageBox.question(self, 'AIME', 'Download %s now? This is the only step that starts a download.' % row.get('model')) != QMessageBox.StandardButton.Yes:
            return
        try:
            aime_gui.http('POST', '/api/discover/pull', {'model': row.get('model'), 'source': row.get('source') or '', 'confirm': True}, timeout=8)
        except Exception as e:
            QMessageBox.warning(self, 'AIME', str(e)[:300])
            return
        QMessageBox.information(self, 'AIME', 'Download started for %s.' % row.get('model'))

    def refresh(self):
        try:
            self.hw = probe()
            self.hw_label.setText('This machine: ' + summary(self.hw))
        except Exception as e:
            self.hw = {'ram_mb': 0, 'disk_free_bytes': 0, 'gpus': [], 'best_vram_mb': 0, 'nvidia': False, 'rtx30plus': False, 'cpu_only': True, 'cpu': 'unknown', 'cpus': 1}
            self.hw_label.setText(f'Could not finish the hardware probe ({e}). Fit ratings may be incomplete.')
        self._refresh_storage_label()
        state = load_state()
        try:
            models = listed_ollama_models()
        except Exception:
            models = None
        from . import storage
        free = self._storage_free()
        ranked = []
        for tool in offerings(self.hw):
            mark = mark_tool(tool, state, models=models)
            ranked.append((tool, mark))
        ranked.sort(key=lambda pair: ({'absent': 0, 'update': 1, 'installed': 2}.get(pair[1]['state'], 0), pair[0]['name'].lower()))
        self.tools = [tool for tool, _mark in ranked]
        self.table.setRowCount(len(self.tools))
        for i, (t, mark) in enumerate(ranked):
            self._fill_row(i, t, mark, storage.size_cell(t['size_label'], t.get('size_bytes') or 0, free))
        self.table.resizeColumnsToContents()
        self.table.resizeRowsToContents()
        missing = [t['id'] for t, mark in ranked if mark['state'] == 'missing']
        if missing:
            append_install_log('Listed as installed, not found: ' + ', '.join(missing))

    def _fill_row(self, i, tool, mark, size_text):
        wrap = QWidget()
        lay = QHBoxLayout(wrap)
        lay.setContentsMargins(2, 0, 2, 0)
        chk = QCheckBox()
        chk.setChecked(False)
        if mark['state'] == 'installed':
            chk.setEnabled(False)
            chk.setAccessibleName(f'{tool["name"]}, {mark["text"]}')
            btn = QPushButton('Reinstall')
            btn.setAccessibleName(f'Reinstall {tool["name"]}')
            btn.clicked.connect(lambda _=False, box=chk: (box.setEnabled(True), box.setChecked(True)))
            lay.addWidget(chk)
            lay.addWidget(btn)
        elif mark['state'] == 'missing':
            chk.setEnabled(True)
            chk.setAccessibleName(f'{tool["name"]}, {mark["text"]}')
            lay.addWidget(chk)
        elif mark['state'] == 'update':
            chk.setEnabled(True)
            chk.setText('Update')
            chk.setAccessibleName(f'Update {tool["name"]}. {mark["text"]}')
            lay.addWidget(chk)
        else:
            chk.setEnabled(True)
            chk.setAccessibleName(f'Install {tool["name"]}')
            lay.addWidget(chk)
        lay.addStretch(1)
        self.table.setCellWidget(i, 0, wrap)
        name = tool['name']
        if already(tool['id']) and mark['state'] == 'absent':
            name += '  (recorded install is missing)'
        if mark['text']:
            name = f'{mark["text"]} — {name}'
        values = (name, tool['summary'], size_text, tool['license'], f"{tool['fit_status']}: {tool['fit_reason']}")
        for col, val in enumerate(values, start=1):
            item = QTableWidgetItem(val)
            if col == 1 and mark['state'] == 'installed':
                item.setForeground(Qt.GlobalColor.darkGreen)
                item.setToolTip(mark['text'] + '. The checkbox stays off until you choose Reinstall.')
            elif col == 1 and mark['state'] == 'missing':
                item.setToolTip(mark['text'] + '. The checkbox stays available so it can be installed again.')
            elif col == 1 and mark['state'] == 'update':
                item.setForeground(Qt.GlobalColor.darkYellow)
                item.setToolTip(mark['text'])
            if col == 5:
                if tool['fit_status'] == 'no':
                    item.setForeground(Qt.GlobalColor.darkRed)
                elif tool['fit_status'] == 'tight':
                    item.setForeground(Qt.GlobalColor.darkYellow)
            if mark['text'] and 'not enough free space' in size_text and col == 3:
                item.setToolTip(size_text)
            if col == 2:
                item.setToolTip(tool['summary'])
            self.table.setItem(i, col, item)
        self.table.item(i, 1).setData(Qt.ItemDataRole.UserRole, tool['id'])

    def _tool_at(self, row):
        if row < 0 or row >= len(self.tools):
            return None
        return self.tools[row]

    def show_selected_license(self):
        t = self._tool_at(self.table.currentRow())
        if not t:
            self._say('Select a row first.')
            return
        LicenseDialog(self, t).exec()

    def _checked_tools(self):
        picked = []
        for i, tool in enumerate(self.tools):
            chk = row_checkbox(self.table.cellWidget(i, 0))
            if chk and chk.isEnabled() and chk.isChecked():
                picked.append(tool)
        return picked

    def install_ticked(self):
        if self.worker and self.worker.isRunning():
            self._say('An install is already running.')
            return
        ticked = self._checked_tools()
        accepted = []
        idx = 0
        while idx < len(ticked):
            tool = ticked[idx]
            remaining = ticked[idx + 1:]
            dialog = LicenseDialog(self, tool, remaining)
            code = dialog.exec()
            if code == ACCEPT_ALL:
                accepted.append(tool['id'])
                accepted.extend(item['id'] for item in remaining)
                break
            if code == QDialog.DialogCode.Accepted:
                accepted.append(tool['id'])
            else:
                self._say(f'Skipped {tool["name"]} (license not accepted).')
            idx += 1
        if not accepted:
            self._say('Nothing to install: no ticked tool was accepted.')
            return
        accepted = self._ensure_voicebox_engine(accepted)
        if not accepted:
            self._say('Nothing to install.')
            return
        win = self.window()
        if hasattr(win, 'offer_remembered_password') and getattr(win, 's_remember', None) is not None and win.s_remember.isChecked():
            win.offer_remembered_password()
        self._maybe_prereqs(accepted)
        self.b_install.setEnabled(False)
        priv, helper = self._priv()
        self.worker = InstallThread(self.tools, accepted, accepted, priv=priv, helper=helper)
        self.worker.line.connect(self.log.appendPlainText)
        self.worker.finished_ok.connect(self._done)
        self.worker.failed.connect(self._fail)
        self.worker.start()

    def _priv(self):
        try:
            from aime_gui import HELPER, helper_present, in_flatpak, run_privileged
            from hosthelper import ensure_host_helper
        except Exception:
            return None, None
        if not helper_present():
            try:
                # Installing the helper itself always asks. Remembered passwords
                # apply only to later allowlisted helper runs.
                from promptgate import purpose_for_argv
                if not ensure_host_helper(lambda argv: run_privileged(argv, user_action=True, purpose=purpose_for_argv(argv)), present=helper_present, in_flatpak=in_flatpak()):
                    return None, None
            except Exception:
                return None, None

        def priv(argv):
            from promptgate import purpose_for_argv
            code, out = run_privileged(argv, allow_remembered=True, user_action=True, purpose=purpose_for_argv(argv))
            if code != 0:
                raise RuntimeError((out or f'The password prompt was cancelled ({code}).').strip())
            return out
        return priv, HELPER

    def _ensure_voicebox_engine(self, accepted):
        if 'voicebox-chatterbox' not in accepted:
            return accepted
        if find_container():
            return accepted
        box = QMessageBox(self)
        box.setWindowTitle('Voicebox needs Podman')
        box.setText(
            'Podman or Docker is not available, so Voicebox cannot be installed. '
            'Install Podman for a rootless setup? Your password is asked once. '
            'The other ticked tools still install either way.'
        )
        yes = box.addButton(PODMAN_OFFER, QMessageBox.ButtonRole.AcceptRole)
        box.addButton('Skip Voicebox', QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is yes:
            priv, helper = self._priv()
            if not priv or not helper:
                self._say('The password helper is not available. Voicebox was skipped.')
            else:
                try:
                    priv([helper, 'install-prereqs', 'podman'])
                except Exception as e:
                    self._say(str(e))
            if find_container():
                return accepted
            self._say('Podman is still not available. Voicebox was skipped.')
        else:
            self._say('Voicebox was skipped (Podman or Docker is not installed).')
        return [tid for tid in accepted if tid != 'voicebox-chatterbox']

    def _maybe_prereqs(self, accepted_ids):
        """If fuse is missing for an AppImage, ask the allowlisted helper. Skip when it is not installed."""
        from .install import _which_host
        needed = []
        kinds = {t['id']: t['kind'] for t in self.tools}
        for tid in accepted_ids:
            kind = kinds.get(tid)
            if kind in ('yue2', 'freevideo') and not (_which_host('fusermount3') or _which_host('fusermount') or shutil.which('fusermount3') or shutil.which('fusermount')):
                needed.append('fuse3')
            if kind == 'voicebox' and not find_container():
                needed.append('podman')
        needed = list(dict.fromkeys(needed))
        if not needed:
            return
        priv, helper = self._priv()
        if not priv or not helper:
            self._say('Host helper is not available; continuing with a per-user install.')
            return
        try:
            from aime_gui import helper_present
            if not helper_present():
                self._say('Host helper is not installed on this system; continuing with a per-user install (no root).')
                return
        except Exception:
            pass
        self._say('Asking for administrator access to install: ' + ', '.join(needed))
        try:
            out = priv([helper, 'install-prereqs', *needed])
            self._say(out or 'helper finished')
        except Exception as e:
            self._say(str(e))

    def choose_storage(self):
        from . import storage
        path = QFileDialog.getExistingDirectory(self, 'Folder for Local AI downloads')
        if not path:
            return
        info = storage.validate(path)
        if info.get('error'):
            self._say(info['error'])
            return
        if info.get('warning'):
            self._say(info['warning'])
        if not storage.destination_ok(info['path'], storage.inventory()):
            self._say('Choose a folder that does not contain the current downloads and is not inside them.')
            return
        if info.get('needs_root'):
            answer = QMessageBox.question(
                self, 'Local AI storage',
                'This folder needs administrator access to create. AIME will ask for your password. You own the folder afterwards.',
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel)
            if answer != QMessageBox.StandardButton.Yes:
                return
            priv, helper = self._priv()
            if not priv or not helper:
                self._say('The password helper is not available.')
                return
            try:
                out = priv([helper, 'prepare-storage', info['path']])
                self._say(out or 'folder prepared')
            except Exception as e:
                self._say(str(e))
                return
            info = storage.validate(info['path'])
            if not info.get('writable'):
                self._say('The folder is still not writable by your user.')
                return
        new = info['path']
        if storage.configured_root() == new:
            self._say('That is already the Local AI folder.')
            return
        if storage.has_downloads():
            answer = QMessageBox.question(
                self, 'Move Local AI downloads', MOVE_CONFIRM,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Yes)
            if answer != QMessageBox.StandardButton.Yes:
                return
            self._start_move(new)
            return
        storage.adopt(new, log=self._say)
        self.refresh()

    def _start_move(self, dest, resume=False):
        if self.mover and self.mover.isRunning():
            self._say('A storage move is already running.')
            return
        self.b_install.setEnabled(False)
        self.b_storage.setEnabled(False)
        self.mover = StorageThread(dest, resume=resume)
        self.mover.line.connect(self.log.appendPlainText)
        self.mover.finished_ok.connect(self._move_done)
        self.mover.failed.connect(self._move_fail)
        self.mover.start()

    def _resume_storage(self):
        from . import storage
        if storage.journal_open():
            self._say('Resuming the Local AI storage move.')
            self._start_move(None, resume=True)

    def _move_done(self):
        self._say('Storage move finished.')
        self.b_install.setEnabled(True)
        self.b_storage.setEnabled(True)
        self.refresh()
        self._wipe_job()

    def _move_fail(self, err):
        self._say('Storage move failed: ' + err)
        self.b_install.setEnabled(True)
        self.b_storage.setEnabled(True)
        self._wipe_job()

    def _done(self, done):
        self._say(f'Done. Installed {len(done)} tool(s). Install log: {install_log_path()}')
        self.b_install.setEnabled(True)
        self.refresh()
        self._wipe_job()

    def _fail(self, err):
        self._say('Install failed: ' + err)
        self.b_install.setEnabled(True)
        self._wipe_job()

    def _wipe_job(self):
        try:
            import privsession
            privsession.wipe_if_job_done()
        except Exception:
            pass
