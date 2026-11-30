"""Settings tab: hardware summary and a pick-list of local AI tools."""
from __future__ import annotations
import os, shutil, traceback
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import (QAbstractItemView, QCheckBox, QDialog, QDialogButtonBox, QHBoxLayout,
                             QLabel, QPlainTextEdit, QPushButton, QTableWidget, QTableWidgetItem,
                             QVBoxLayout, QWidget)
from .hardware import probe, summary
from .catalog import offerings
from .install import already, install_selected, load_state
from .wire import wire_installed

class LicenseDialog(QDialog):
    def __init__(self, parent, tool):
        super().__init__(parent)
        self.setWindowTitle(f'License: {tool["name"]}')
        self.setMinimumWidth(640)
        self.setMinimumHeight(420)
        v = QVBoxLayout(self)
        v.addWidget(QLabel(f'<b>{tool["name"]}</b> — {tool["license"]}'))
        body = QPlainTextEdit()
        body.setReadOnly(True)
        body.setPlainText(tool.get('license_text') or tool['license'])
        v.addWidget(body, 1)
        bb = QDialogButtonBox()
        self.yes = bb.addButton('Accept and install this one', QDialogButtonBox.ButtonRole.AcceptRole)
        self.no = bb.addButton('Skip', QDialogButtonBox.ButtonRole.RejectRole)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)


class InstallThread(QThread):
    line = pyqtSignal(str)
    finished_ok = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, tools, selected, accepted, model_for_cline=None):
        super().__init__()
        self.tools, self.selected, self.accepted = tools, selected, accepted
        self.model_for_cline = model_for_cline

    def run(self):
        try:
            def log(msg):
                self.line.emit(str(msg))
            done = install_selected(self.tools, self.selected, self.accepted, log=log, model_for_cline=self.model_for_cline)
            wire_installed(done, log=log)
            self.finished_ok.emit(done)
        except Exception as e:
            self.failed.emit(f'{e}\n{traceback.format_exc()}')


class LocalAiPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.hw = None
        self.tools = []
        self.worker = None
        v = QVBoxLayout(self)
        v.addWidget(QLabel('<b>Local AI tools</b>'))
        intro = QLabel(
            'AIME looks at this machine, then lists free local tools that can run here — the ones from the open-source alternatives video, plus models that fit. '
            'Nothing is downloaded until you tick it, read the license, and accept. Every service is bound to 127.0.0.1 only. AIME never gets passwordless root.'
        )
        intro.setWordWrap(True)
        v.addWidget(intro)
        self.hw_label = QLabel('Looking at this machine…')
        self.hw_label.setWordWrap(True)
        v.addWidget(self.hw_label)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(['Install', 'Tool', 'What it does', 'Size', 'License', 'This machine'])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setStretchLastSection(True)
        v.addWidget(self.table, 2)
        row = QHBoxLayout()
        self.b_refresh = QPushButton('Refresh hardware')
        self.b_license = QPushButton('Read license of selected row')
        self.b_install = QPushButton('Install ticked tools…')
        self.b_refresh.clicked.connect(self.refresh)
        self.b_license.clicked.connect(self.show_selected_license)
        self.b_install.clicked.connect(self.install_ticked)
        row.addWidget(self.b_refresh)
        row.addWidget(self.b_license)
        row.addWidget(self.b_install)
        row.addStretch(1)
        v.addLayout(row)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(160)
        self.log.setPlaceholderText('Install progress will appear here.')
        v.addWidget(self.log)
        self.refresh()

    def refresh(self):
        try:
            self.hw = probe()
            self.hw_label.setText('This machine: ' + summary(self.hw))
        except Exception as e:
            self.hw = {'ram_mb': 0, 'disk_free_bytes': 0, 'gpus': [], 'best_vram_mb': 0, 'nvidia': False, 'rtx30plus': False, 'cpu_only': True, 'cpu': 'unknown', 'cpus': 1}
            self.hw_label.setText(f'Could not finish the hardware probe ({e}). Fit ratings may be incomplete.')
        self.tools = offerings(self.hw)
        state = load_state()
        self.table.setRowCount(len(self.tools))
        for i, t in enumerate(self.tools):
            chk = QCheckBox()
            chk.setEnabled(not already(t['id'], state))
            if already(t['id'], state):
                chk.setToolTip('Already installed')
            self.table.setCellWidget(i, 0, chk)
            name = t['name']
            if already(t['id'], state):
                name += '  (installed)'
            for col, val in enumerate((name, t['summary'], t['size_label'], t['license'], f"{t['fit_status']}: {t['fit_reason']}"), start=1):
                item = QTableWidgetItem(val)
                if col == 5:
                    if t['fit_status'] == 'no':
                        item.setForeground(Qt.GlobalColor.darkRed)
                    elif t['fit_status'] == 'tight':
                        item.setForeground(Qt.GlobalColor.darkYellow)
                self.table.setItem(i, col, item)
            # Do not tick tools that cannot run here; the user can still tick them after reading the reason.
            self.table.item(i, 1).setData(Qt.ItemDataRole.UserRole, t['id'])
        self.table.resizeColumnsToContents()

    def _tool_at(self, row):
        if row < 0 or row >= len(self.tools):
            return None
        return self.tools[row]

    def show_selected_license(self):
        t = self._tool_at(self.table.currentRow())
        if not t:
            self.log.appendPlainText('Select a row first.')
            return
        LicenseDialog(self, t).exec()

    def install_ticked(self):
        if self.worker and self.worker.isRunning():
            self.log.appendPlainText('An install is already running.')
            return
        selected, accepted = [], []
        for i, t in enumerate(self.tools):
            chk = self.table.cellWidget(i, 0)
            if not chk or not chk.isChecked():
                continue
            selected.append(t['id'])
            d = LicenseDialog(self, t)
            if d.exec() == QDialog.DialogCode.Accepted:
                accepted.append(t['id'])
            else:
                self.log.appendPlainText(f'Skipped {t["name"]} (license not accepted).')
        if not accepted:
            self.log.appendPlainText('Nothing to install: no ticked tool was accepted.')
            return
        win = self.window()
        if hasattr(win, 'offer_remembered_password') and getattr(win, 's_remember', None) is not None and win.s_remember.isChecked():
            win.offer_remembered_password()
        self._maybe_prereqs(accepted)
        self.b_install.setEnabled(False)
        self.worker = InstallThread(self.tools, accepted, accepted)
        self.worker.line.connect(self.log.appendPlainText)
        self.worker.finished_ok.connect(self._done)
        self.worker.failed.connect(self._fail)
        self.worker.start()

    def _maybe_prereqs(self, accepted_ids):
        """If fuse/podman are missing for a selected app, try the allowlisted host helper. Skip if the helper is not installed."""
        needed = []
        kinds = {t['id']: t['kind'] for t in self.tools}
        for tid in accepted_ids:
            kind = kinds.get(tid)
            if kind in ('yue2', 'freevideo') and shutil.which('fusermount') is None and shutil.which('fusermount3') is None:
                needed.append('fuse3')
            if kind == 'voicebox' and shutil.which('podman') is None and shutil.which('docker') is None:
                needed.append('podman')
        needed = list(dict.fromkeys(needed))
        if not needed:
            return
        try:
            from aime_gui import HELPER, helper_present, run_privileged
        except Exception:
            self.log.appendPlainText('Host helper is not available; continuing with a per-user install.')
            return
        if not helper_present():
            self.log.appendPlainText('Host helper is not installed on this system; continuing with a per-user install (no root).')
            return
        self.log.appendPlainText('Asking for administrator access to install: ' + ', '.join(needed))
        code, out = run_privileged([HELPER, 'install-prereqs', *needed], allow_remembered=True)
        self.log.appendPlainText(out or f'helper exit {code}')

    def _done(self, done):

        self.log.appendPlainText(f'Done. Installed {len(done)} tool(s).')
        self.b_install.setEnabled(True)
        self.refresh()
        try:
            import privsession
            privsession.wipe_if_job_done()
        except Exception:
            pass

    def _fail(self, err):
        self.log.appendPlainText('Install failed:\n' + err)
        self.b_install.setEnabled(True)
        try:
            import privsession
            privsession.wipe_if_job_done()
        except Exception:
            pass
