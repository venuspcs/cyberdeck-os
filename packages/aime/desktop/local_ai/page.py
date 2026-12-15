"""Settings tab: hardware summary and a pick-list of local AI tools."""
from __future__ import annotations
import os, shutil
from PyQt6.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QFileDialog, QGroupBox, QHBoxLayout,
                             QHeaderView, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea,
                             QSizePolicy, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)
from .hardware import probe, summary
from .catalog import offerings, special_note
from sectionresize import VerticalSection
from .install import (already, append_install_log, find_container, install_log_path, install_selected,
                      listed_ollama_models, load_state, mark_tool)
from .wire import wire_installed
from .columns import apply_columns
from .manage import batch_download_prompt, installed_tool_rows, plan_uninstall, visible_model_rows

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


class SearchThread(QThread):
    done = pyqtSignal(int, object, str)

    def __init__(self, gen, path):
        super().__init__()
        self.gen = gen
        self.path = path

    def run(self):
        try:
            import aime_gui
            res = aime_gui.http('GET', self.path, timeout=20)
            self.done.emit(self.gen, res if isinstance(res, dict) else {}, '')
        except Exception as exc:
            self.done.emit(self.gen, {}, str(exc)[:300])


class CatalogThread(QThread):
    done = pyqtSignal(object, str)

    def run(self):
        try:
            from .sources import collect_third_party_checked
            tools, err = collect_third_party_checked(True)
            self.done.emit(tools, err)
        except Exception as exc:
            self.done.emit([], str(exc)[:300])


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
        sections = QWidget()
        sv = QVBoxLayout(sections)
        sv.setContentsMargins(0, 0, 0, 0)
        self.installed_box = QGroupBox('Installed Models')
        iv = QVBoxLayout(self.installed_box)
        self.installed_note = QLabel('')
        self.installed_note.setWordWrap(True)
        iv.addWidget(self.installed_note)
        self.installed_models = QTableWidget(0, 2)
        self.installed_models.setHorizontalHeaderLabels(['', 'Model'])
        self.installed_models.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.installed_models.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.installed_models.verticalHeader().setVisible(False)
        apply_columns(self.installed_models, 'models.installed')
        self.models_section = VerticalSection('tools.installed_models', self.installed_models, 180, label='Installed Models')
        iv.addWidget(self.models_section)
        self.b_model_remove = QPushButton('Uninstall selected models…')
        self.b_model_remove.clicked.connect(self.uninstall_selected_models)
        iv.addWidget(self.b_model_remove)
        self.tools_box = QGroupBox('Installed Tools')
        tool_v = QVBoxLayout(self.tools_box)
        self.installed_tools = QTableWidget(0, 3)
        self.installed_tools.setHorizontalHeaderLabels(['', 'Tool', 'This machine'])
        self.installed_tools.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.installed_tools.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.installed_tools.verticalHeader().setVisible(False)
        apply_columns(self.installed_tools, 'tools.installed')
        self.tools_section = VerticalSection('tools.installed_tools', self.installed_tools, 180, label='Installed Tools')
        tool_v.addWidget(self.tools_section)
        self.b_tool_remove = QPushButton('Uninstall selected tools…')
        self.b_tool_remove.clicked.connect(self.uninstall_selected_tools)
        tool_v.addWidget(self.b_tool_remove)
        catalog = QGroupBox('Tools')
        self.catalog_box = catalog
        cv = QVBoxLayout(catalog)
        self.tool_show_installed = QCheckBox('Show installed')
        self.tool_show_installed.setChecked(False)
        self.tool_show_installed.toggled.connect(lambda _on: self._paint_tools())
        from .sources import third_party_enabled
        self.third_party = QCheckBox('Check 3rd Party Sources')
        self.third_party.setChecked(third_party_enabled())
        self.third_party.toggled.connect(self._third_party_toggled)
        # 2.0.2: search box beside the checkboxes; filters the tools list as you type
        from PyQt6.QtWidgets import QLineEdit as _QLineEdit
        self.tool_filter = _QLineEdit(); self.tool_filter.setPlaceholderText('Search tools (e.g. code)'); self.tool_filter.setClearButtonEnabled(True)
        self.tool_filter.textChanged.connect(lambda _t: self._apply_tool_filter())
        boxes = QHBoxLayout(); boxes.addWidget(self.tool_show_installed); boxes.addWidget(self.third_party); boxes.addWidget(self.tool_filter, 1)
        cv.addLayout(boxes)
        self.catalog_status = QLabel('')
        self.catalog_status.setWordWrap(True)
        cv.addWidget(self.catalog_status)
        self._extra_tools = []
        self._catalog_thread = None
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(['Install', 'Tool', 'What it does', 'Size', 'License', 'This machine'])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(False)
        self.table.setTextElideMode(Qt.TextElideMode.ElideRight)
        apply_columns(self.table, 'tools.catalog')
        self.catalog_section = VerticalSection('tools.catalog', self.table, 220, label='Available tools')
        cv.addWidget(self.catalog_section)
        row = QHBoxLayout()
        self.b_refresh = QPushButton('Refresh hardware')
        self.b_search_third = QPushButton('Search 3rd party sources')
        self.b_license = QPushButton('Read license of selected row')
        self.b_install = QPushButton('Install ticked tools…')
        self.b_refresh.clicked.connect(self._refresh_clicked)
        self.b_search_third.setEnabled(self.third_party.isChecked())
        self.b_search_third.clicked.connect(self._search_third_party)
        self.b_license.clicked.connect(self.show_selected_license)
        self.b_install.clicked.connect(self.install_ticked)
        row.addWidget(self.b_refresh)
        row.addWidget(self.b_search_third)
        row.addWidget(self.b_license)
        row.addWidget(self.b_install)
        row.addStretch(1)
        cv.addLayout(row)
        db = QGroupBox('Model database')
        self.database_box = db
        dv = QVBoxLayout(db)
        dv.addWidget(QLabel('Search the live Ollama library and Hugging Face GGUF models. The list is saved on this computer and still opens with no connection. Nothing is downloaded until you confirm.'))
        filters = QHBoxLayout()
        self.model_q = QLineEdit()
        self.model_q.setPlaceholderText('Search models, or leave blank to browse')
        self.model_task = QComboBox()
        self.model_task.addItems(['any', 'code', 'chat', 'reason', 'vision'])
        self.model_size = QComboBox()
        self.model_size.addItem('Any size', 0)
        self.model_size.addItem('4 GB or smaller', 4)
        self.model_size.addItem('8 GB or smaller', 8)
        self.model_size.addItem('16 GB or smaller', 16)
        self.model_size.addItem('32 GB or smaller', 32)
        self.model_fit = QCheckBox('Only models that fit this machine')
        self.model_fit.setChecked(True)
        self.model_unfiltered = QCheckBox('Unfiltered')
        self.model_unfiltered.setToolTip('Show only uncensored / abliterated models this machine can run. No model is bundled; you still download it yourself.')
        self.model_show_installed = QCheckBox('Show installed')
        self.model_show_installed.setChecked(False)
        self.model_show_installed.toggled.connect(lambda _on: self._paint_model_rows())
        self.b_model_search = QPushButton('Search')
        self.b_model_search.clicked.connect(self.find_models)
        filters.addWidget(self.model_q, 1)
        filters.addWidget(self.model_task)
        filters.addWidget(self.model_size)
        filters.addWidget(self.model_fit)
        filters.addWidget(self.model_unfiltered)
        filters.addWidget(self.model_show_installed)
        filters.addWidget(self.b_model_search)
        dv.addLayout(filters)
        self.model_note = QLabel('')
        self.model_note.setWordWrap(True)
        dv.addWidget(self.model_note)
        self.model_table = QTableWidget(0, 7)
        self.model_table.setHorizontalHeaderLabels(['', 'Model', 'Source', 'Size', 'Quant', 'License', 'This machine'])
        self.model_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.model_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.model_table.verticalHeader().setVisible(False)
        self.model_table.verticalHeader().setDefaultSectionSize(28)
        self.model_table.setAlternatingRowColors(True)
        self.model_table.setWordWrap(False)
        self.model_table.setTextElideMode(Qt.TextElideMode.ElideRight)
        apply_columns(self.model_table, 'models.database')
        self.results_section = VerticalSection('tools.model_results', self.model_table, 260, label='Model database results')
        dv.addWidget(self.results_section)
        self.b_model_pull = QPushButton('Download selected…')
        self.b_model_pull.clicked.connect(self.pull_selected_model)
        dv.addWidget(self.b_model_pull)
        self.model_rows = []
        self.installed_rows = []
        self.installed_model_names = []
        self._search_gen = 0
        self._searcher = None
        self._pull_since = 0
        self._pull_timer = QTimer(self)
        self._pull_timer.timeout.connect(self._poll_pull)
        sv.addWidget(self.installed_box)
        sv.addWidget(db)
        sv.addWidget(self.tools_box)
        sv.addWidget(catalog)
        log_box = QGroupBox('Install log')
        self.log_box = log_box
        lv = QVBoxLayout(log_box)
        self.log_label = QLabel('Install log: ' + install_log_path())
        self.log_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.log_label.setWordWrap(True)
        lv.addWidget(self.log_label)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setPlaceholderText('Install progress will appear here.')
        self.log_section = VerticalSection('tools.install_log', self.log, 140, minimum=96, label='Install log')
        lv.addWidget(self.log_section)
        sv.addWidget(log_box)
        sections.setMinimumWidth(0)
        for box in (self.installed_box, self.tools_box, self.catalog_box, self.database_box, self.log_box):
            box.setMinimumWidth(0)
        self.model_q.setMinimumWidth(0)
        self.model_task.setMinimumWidth(0)
        self.model_size.setMinimumWidth(0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(sections)
        v.addWidget(scroll, 1)
        try:
            from .install import migrate_shadowed_host_config, migrate_shadowed_host_data
            migrate_shadowed_host_config(log=self._say)
            migrate_shadowed_host_data(log=self._say)
        except Exception as e:
            self._say('Could not copy the old host folder: ' + str(e)[:200])
        self.refresh()
        if self.third_party.isChecked():
            QTimer.singleShot(0, self._search_third_party)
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
        self._search_gen += 1
        gen = self._search_gen
        q = self.model_q.text().strip()
        task = self.model_task.currentText()
        fit = '1' if self.model_fit.isChecked() else '0'
        maxgb = int(self.model_size.currentData() or 0)
        unf = '1' if self.model_unfiltered.isChecked() else '0'
        path = '/api/discover?q=%s&task=%s&fit=%s&maxgb=%s&unfiltered=%s' % (
            urllib.parse.quote(q), urllib.parse.quote('' if task == 'any' else task), fit, maxgb, unf)
        self.model_note.setText('Searching…')
        self.b_model_search.setEnabled(False)
        worker = SearchThread(gen, path)
        self._searcher = worker
        worker.done.connect(self._apply_search)
        worker.start()

    def _apply_search(self, gen, res, err):
        if gen != self._search_gen:
            return
        self.b_model_search.setEnabled(True)
        if err:
            self.model_note.setText('Search did not finish. ' + err)
            QMessageBox.warning(self, 'AIME', err)
            return
        self._search_raw = list((res or {}).get('rows') or [])
        self._search_offline = bool((res or {}).get('offline'))
        self._paint_model_rows()

    def _paint_model_rows(self):
        rows = visible_model_rows(
            getattr(self, '_search_raw', None) or [],
            self.model_fit.isChecked(),
            getattr(self, 'installed_model_names', None) or [],
            self.model_show_installed.isChecked(),
        )
        self.model_rows = rows
        where = ' Saved catalog, no connection.' if getattr(self, '_search_offline', False) else ''
        self.model_note.setText('%d model%s.%s' % (len(rows), '' if len(rows) == 1 else 's', where))
        self.model_table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            if r.get('installed'):
                mark = 'Installed'
            else:
                mark = 'fits' if r.get('fit') else 'too big'
            box = QCheckBox()
            box.setAccessibleName('Select ' + str(r.get('model') or ''))
            if r.get('installed'):
                box.setEnabled(False)
                box.setChecked(False)
            self.model_table.setCellWidget(i, 0, box)
            if not r.get('installed') and r.get('source') == 'huggingface' and not r.get('sizeGB'): mark = 'pick a file'
            vals = (r.get('model') or '', r.get('source') or '', ('%s GB' % r.get('sizeGB')) if r.get('sizeGB') else 'see files', r.get('quant') or '', r.get('license') or '', mark)   # 2.8.0: no fake 0 GB
            for col, val in enumerate(vals, start=1):
                item = QTableWidgetItem(str(val))
                item.setToolTip(str(r.get('why') or val))
                if col == 6 and r.get('installed'):
                    item.setForeground(Qt.GlobalColor.darkGreen)
                elif col == 6 and not r.get('fit'):
                    item.setForeground(Qt.GlobalColor.darkRed)
                self.model_table.setItem(i, col, item)
        if not rows and not getattr(self, '_search_raw', None):
            self.model_note.setText('0 models. Nothing matched that search.' + where)

    def _checked_models(self):
        picked = []
        for i, row in enumerate(self.model_rows):
            box = row_checkbox(self.model_table.cellWidget(i, 0))
            if box and box.isChecked():
                picked.append(row)
        return picked

    def pick_hf_file(self, repo, prefer_quant=None):
        import aime_gui
        from .hfpick import HfPickDialog
        HfPickDialog(self, aime_gui.http, aime_gui.bg, repo, self._say, prefer_quant=prefer_quant).exec()

    def pull_selected_model(self):
        import aime_gui
        rows = self._checked_models()
        if not rows:
            QMessageBox.information(self, 'AIME', 'Tick one or more models first. Nothing is downloaded on its own.')
            return
        hf = [r for r in rows if r.get('source') == 'huggingface']
        rows = [r for r in rows if r.get('source') != 'huggingface']
        # 2.9.3: curated HF rows with owner/name:QUANT + sizeGB get one-click pull; else open picker with clean repo id
        for r in hf:
            model = r.get('model') or ''
            tail = model.rsplit('/', 1)[-1]
            has_quant = ':' in tail
            prefer = tail.split(':', 1)[1] if has_quant else (r.get('quant') or '')
            repo = model.rsplit(':', 1)[0] if has_quant else model
            if has_quant and r.get('sizeGB'):
                try:
                    aime_gui.http('POST', '/api/discover/pull', {'model': model, 'source': 'huggingface', 'confirm': True}, timeout=8)
                    self._say('Download queued (preferred %s): %s' % (prefer or 'GGUF', model))
                    self._pull_since = 0
                    if not self._pull_timer.isActive():
                        self._pull_timer.start(700)
                except Exception as e:
                    self._say('Direct pull failed for %s (%s); opening file picker…' % (model, str(e)[:120]))
                    self.pick_hf_file(repo, prefer_quant=prefer)
            else:
                self.pick_hf_file(repo, prefer_quant=prefer or None)
        if not rows: return
        if QMessageBox.question(self, 'AIME', batch_download_prompt(rows)) != QMessageBox.StandardButton.Yes:
            return
        started = []
        for row in rows:
            try:
                aime_gui.http('POST', '/api/discover/pull', {'model': row.get('model'), 'source': row.get('source') or '', 'confirm': True}, timeout=8)
                started.append(row.get('model') or '')
            except Exception as e:
                self._say('Could not start %s: %s' % (row.get('model'), str(e)[:200]))
        if not started:
            return
        self._say('Download queued: ' + ', '.join(started))
        self._pull_since = 0
        if not self._pull_timer.isActive():
            self._pull_timer.start(700)

    def _poll_pull(self):
        import aime_gui
        try:
            res = aime_gui.http('GET', '/api/discover/progress?since=%s' % self._pull_since, timeout=8)
        except Exception as e:
            self._say('Install log: ' + str(e)[:200])
            self._pull_timer.stop()
            return
        if not isinstance(res, dict):
            return
        for line in res.get('lines') or []:
            self._say(str(line))
        self._pull_since = int(res.get('next') or self._pull_since)
        if res.get('done'):
            self._pull_timer.stop()
            self._say(('Download FAILED: %s. Refreshing the list.' % res.get('error')) if res.get('error') else 'Download finished. Refreshing installed models and tools.')   # 2.8.0
            self.refresh()
            win = self.window()
            if hasattr(win, 'poll'):
                win.poll()

    def _refresh_clicked(self):
        self.refresh()
        if self.third_party.isChecked():
            self._search_third_party()

    def _third_party_toggled(self, on):
        from .sources import read_cache, save_third_party
        enabled = bool(on)
        save_third_party(enabled)
        self.b_search_third.setEnabled(enabled)
        if not enabled:
            self._extra_tools = []
            self.catalog_status.setText('')
            self.refresh()
            return
        self._extra_tools = read_cache()
        self.refresh()
        self._search_third_party()

    def _search_third_party(self):
        if not self.third_party.isChecked():
            return
        if self._catalog_thread and self._catalog_thread.isRunning():
            return
        self.b_search_third.setEnabled(False)
        self.catalog_status.setText('Searching 3rd party sources...')
        worker = CatalogThread()
        self._catalog_thread = worker
        worker.done.connect(self._catalog_ready)
        worker.start()

    def _catalog_ready(self, tools, err):
        self.b_search_third.setEnabled(self.third_party.isChecked())
        if not self.third_party.isChecked():
            self.catalog_status.setText('')
            return
        if err:
            self.catalog_status.setText('3rd-party search failed: ' + err)
            self._say(err)
        elif tools:
            self.catalog_status.setText('Found %s 3rd-party source(s).' % len(tools))
        else:
            self.catalog_status.setText('No 3rd-party sources found.')
        if tools:
            self._extra_tools = tools
        self.refresh()

    def _review_mcp(self, tool):
        d = QDialog(self)
        d.setWindowTitle('Review ' + tool['name'])
        d.setMinimumWidth(520)
        v = QVBoxLayout(d)
        note = QLabel(tool.get('license_text') or tool.get('summary') or '')
        note.setWordWrap(True)
        v.addWidget(note)
        if tool.get('remote'):
            net = QLabel('uses the internet')
            net.setStyleSheet('font-weight: bold;')
            v.addWidget(net)
        command = ' '.join(tool.get('argv') or []) or (tool.get('remote') or 'no local command')
        body = QPlainTextEdit(command)
        body.setReadOnly(True)
        body.setMaximumHeight(80)
        v.addWidget(body)
        fields = {}
        for key in tool.get('keys') or []:
            v.addWidget(QLabel(key.get('name') or 'key'))
            edit = QLineEdit()
            edit.setEchoMode(QLineEdit.EchoMode.Password)
            edit.setPlaceholderText(key.get('description') or '')
            v.addWidget(edit)
            fields[key.get('name') or 'key'] = edit
        buttons = QHBoxLayout()
        yes = QPushButton('Add this server')
        no = QPushButton('Skip')
        yes.clicked.connect(d.accept)
        no.clicked.connect(d.reject)
        buttons.addWidget(yes)
        buttons.addWidget(no)
        v.addLayout(buttons)
        if d.exec() != QDialog.DialogCode.Accepted:
            return False
        tool['reviewed'] = True
        tool['mcp_entry'] = {
            'name': tool.get('name'),
            'argv': list(tool.get('argv') or []),
            'env': {name: box.text() for name, box in fields.items() if box.text()},
            'remote': tool.get('remote') or '',
        }
        return True

    def _review_flatpak(self, tool):
        from .sources import flatpak_install_argv
        try:
            argv = flatpak_install_argv(tool.get('flatpak_id'))
        except ValueError as exc:
            self._say(str(exc))
            return False
        if QMessageBox.question(self, 'AIME', 'Install with this command?\n\n' + ' '.join(argv)) != QMessageBox.StandardButton.Yes:
            return False
        tool['reviewed'] = True
        return True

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
        catalog = list(offerings(self.hw))
        if self.third_party.isChecked():
            catalog.extend(self._extra_tools or [])
        for tool in catalog:
            mark = mark_tool(tool, state, models=models)
            ranked.append((tool, mark))
        ranked.sort(key=lambda pair: (
            {'Recommended': 0, 'MCP Registry': 1, 'Flathub': 2}.get(pair[0].get('source') or 'Recommended', 9),
            {'absent': 0, 'update': 1, 'installed': 2}.get(pair[1]['state'], 0),
            pair[0]['name'].lower(),
        ))
        self._ranked = ranked
        self._tool_free = free
        self._all_tools = [tool for tool, _mark in ranked]
        self._paint_tools()
        self._fill_installed_models(models)
        self._fill_installed_tools(state)
        missing = [t['id'] for t, mark in ranked if mark['state'] == 'missing']
        if missing:
            append_install_log('Listed as installed, not found: ' + ', '.join(missing))

    def _fill_installed_models(self, models):
        names = []
        if models is None:
            self.installed_note.setText('Ollama did not answer, so installed models cannot be listed yet.')
        else:
            for model in models:
                name = model.get('name') if isinstance(model, dict) else str(model)
                if name and '-aime:' not in name:
                    names.append(name)
            self.installed_note.setText(f'{len(names)} installed model(s).')
        self.installed_model_names = names
        self.installed_models.setRowCount(len(names))
        for i, name in enumerate(names):
            box = QCheckBox()
            box.setAccessibleName('Select ' + name)
            self.installed_models.setCellWidget(i, 0, box)
            self.installed_models.setItem(i, 1, QTableWidgetItem(name))

    def _apply_tool_filter(self):
        q = self.tool_filter.text().strip().lower() if hasattr(self, 'tool_filter') else ''
        for r in range(self.table.rowCount()):
            text = ' '.join((self.table.item(r, c).text() if self.table.item(r, c) else '') for c in range(1, self.table.columnCount())).lower()
            self.table.setRowHidden(r, bool(q) and not all(w in text for w in q.split()))

    def _paint_tools(self):
        out = self._paint_tools_inner()
        self._apply_tool_filter()
        return out

    def _paint_tools_inner(self):
        from . import storage
        show = self.tool_show_installed.isChecked()
        visible = []
        for tool, mark in getattr(self, '_ranked', None) or []:
            if mark['state'] == 'installed' and not show:
                continue
            visible.append((tool, mark))
        self.tools = [tool for tool, _mark in visible]
        free = getattr(self, '_tool_free', 0)
        self.table.setRowCount(len(self.tools))
        for i, (tool, mark) in enumerate(visible):
            self._fill_row(i, tool, mark, storage.size_cell(tool['size_label'], tool.get('size_bytes') or 0, free))
        self.table.resizeRowsToContents()

    def _fill_installed_tools(self, state):
        self.installed_rows = installed_tool_rows(getattr(self, '_all_tools', None) or self.tools, state)
        self.installed_tools.setRowCount(len(self.installed_rows))
        for i, row in enumerate(self.installed_rows):
            box = QCheckBox()
            box.setAccessibleName('Select ' + row['name'])
            self.installed_tools.setCellWidget(i, 0, box)
            self.installed_tools.setItem(i, 1, QTableWidgetItem(row['name']))
            fit = row.get('fit_status') or ''
            reason = row.get('fit_reason') or ''
            label = f'{fit}: {reason}'.strip(': ')
            item = QTableWidgetItem(label or 'installed')
            if fit == 'no':
                item.setForeground(Qt.GlobalColor.darkRed)
            self.installed_tools.setItem(i, 2, item)

    def uninstall_selected_tools(self):
        ids = []
        for i, row in enumerate(self.installed_rows):
            box = row_checkbox(self.installed_tools.cellWidget(i, 0))
            if box and box.isChecked():
                ids.append(row['id'])
        if not ids:
            QMessageBox.information(self, 'AIME', 'Tick one or more installed tools first. Nothing is removed on its own.')
            return
        names = ', '.join(row['name'] for row in self.installed_rows if row['id'] in ids)
        if QMessageBox.question(self, 'AIME', f'Uninstall {names}? This removes them from this computer.') != QMessageBox.StandardButton.Yes:
            return
        from . import storage
        roots = [storage.tools_path(), storage.configured_root()]
        plan = plan_uninstall(self.installed_rows, ids, True, roots)
        if not plan.get('ok'):
            self._say(plan.get('error') or 'Uninstall was not confirmed.')
            return
        import os
        import shutil
        for path in plan['delete']:
            try:
                if os.path.isdir(path) and not os.path.islink(path):
                    shutil.rmtree(path)
                else:
                    os.remove(path)
            except OSError as exc:
                self._say(f'Could not delete {path}: {exc}')
        if plan['ollama']:
            self._remove_ollama(plan['ollama'])
        state = load_state()
        for tid in plan['ids']:
            state.pop(tid, None)
        from .install import save_state
        save_state(state)
        self._say('Uninstalled: ' + ', '.join(plan['ids']))
        self.refresh()

    def uninstall_selected_models(self):
        names = []
        for i, name in enumerate(self.installed_model_names):
            box = row_checkbox(self.installed_models.cellWidget(i, 0))
            if box and box.isChecked():
                names.append(name)
        if not names:
            QMessageBox.information(self, 'AIME', 'Tick one or more installed models first. Nothing is removed on its own.')
            return
        if QMessageBox.question(self, 'AIME', 'Uninstall %s? This runs ollama rm. Nothing is deleted until you confirm.' % ', '.join(names)) != QMessageBox.StandardButton.Yes:
            return
        self._remove_ollama(names)
        self.refresh()
        win = self.window()
        if hasattr(win, 'poll'):
            win.poll()

    def _remove_ollama(self, names):
        import aime_gui
        for name in names:
            try:
                aime_gui.http('POST', '/api/models/remove', {'model': name, 'confirm': True}, timeout=20)
                self._say('Removed model ' + name)
            except Exception as exc:
                self._say('Could not remove %s: %s' % (name, str(exc)[:200]))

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
        name = (tool.get('source') or 'Recommended') + ' — ' + tool['name']
        if already(tool['id']) and mark['state'] == 'absent':
            name += '  (recorded install is missing)'
        if mark['text']:
            name = f'{mark["text"]} — {name}'
        machine = 'Installed' if mark['state'] == 'installed' else f"{tool['fit_status']}: {tool['fit_reason']}"
        values = (name, tool['summary'], size_text, tool['license'], machine)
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
        confirmed = []
        by_id = {tool['id']: tool for tool in self._all_tools}
        for tid in accepted:
            tool = by_id.get(tid)
            if not tool:
                continue
            if tool.get('kind') == 'mcp' and not self._review_mcp(tool):
                self._say('Skipped ' + tool['name'] + ' (command not reviewed).')
                continue
            if tool.get('kind') == 'flatpak' and not self._review_flatpak(tool):
                self._say('Skipped ' + tool['name'] + ' (install not confirmed).')
                continue
            confirmed.append(tid)
        accepted = confirmed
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
