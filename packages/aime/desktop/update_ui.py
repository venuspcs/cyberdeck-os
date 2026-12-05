"""About-tab update controls. The check and the install stay in the user account."""
from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.request

from PyQt6.QtCore import QThread, QTimer, pyqtSignal
from PyQt6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget

from updatecheck import (
    OFFLINE, Offline, auto_due, check_now, command_is_user_level, host_flatpak_argv,
    load_update_settings, parse_remote_lines, prepare_github_install, prepare_remote_install,
    save_update_settings,
)

APP_ID = 'io.github.venuspcs.AIME'
SCHEDULE_ITEMS = (
    ('Manual', 'manual'),
    ('Daily', 'daily'),
    ('Weekly', 'weekly'),
    ('Monthly', 'monthly'),
    ('Never', 'never'),
)


class _CheckThread(QThread):
    done = pyqtSignal(object, str)

    def __init__(self, current):
        super().__init__()
        self.current = current

    def run(self):
        try:
            result = check_now(self.current, list_user_remotes, remote_app_version, fetch_github_releases)
            self.done.emit(result, '')
        except Exception as exc:
            self.done.emit({'ok': False, 'offline': True, 'message': OFFLINE, 'newer': False}, str(exc)[:200])


def list_user_remotes():
    try:
        out = subprocess.run(host_flatpak_argv(['flatpak', 'remotes', '--user', '--columns=name,url']), capture_output=True, text=True, timeout=8)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Offline(str(exc)) from exc
    return parse_remote_lines(out.stdout or '')


def remote_app_version(name):
    try:
        out = subprocess.run(host_flatpak_argv(['flatpak', 'remote-info', '--user', name, APP_ID]), capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Offline(str(exc)) from exc
    if out.returncode != 0:
        return ''
    for line in (out.stdout or '').splitlines():
        if line.lower().startswith('version:'):
            return line.split(':', 1)[1].strip()
    return ''


def fetch_github_releases():
    req = urllib.request.Request(
        'https://api.github.com/repos/venuspcs/cyberdeck-os/releases?per_page=30',
        headers={'user-agent': 'AIME-update', 'accept': 'application/vnd.github+json'},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode() or '[]')
    except Exception as exc:
        raise Offline(str(exc)) from exc
    return data if isinstance(data, list) else []


class UpdatePanel(QWidget):
    def __init__(self, version, parent=None):
        super().__init__(parent)
        self.version = version
        self.info = None
        self._worker = None
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        title = QLabel('<b>Updates</b>')
        v.addWidget(title)
        row = QHBoxLayout()
        row.addWidget(QLabel('Check'))
        self.schedule = QComboBox()
        for label, key in SCHEDULE_ITEMS:
            self.schedule.addItem(label, key)
        self.schedule.currentIndexChanged.connect(self._save_schedule)
        row.addWidget(self.schedule)
        self.check_btn = QPushButton('Check now')
        self.check_btn.clicked.connect(lambda: self.check(False))
        row.addWidget(self.check_btn)
        row.addStretch(1)
        v.addLayout(row)
        self.status = QLabel('Updates are checked on the schedule above. A download starts only after you confirm.')
        self.status.setWordWrap(True)
        v.addWidget(self.status)
        self.notes = QPlainTextEdit()
        self.notes.setReadOnly(True)
        self.notes.setPlaceholderText('Release notes appear here.')
        self.notes.setMinimumHeight(80)
        self.notes.setMaximumHeight(160)
        v.addWidget(self.notes)
        actions = QHBoxLayout()
        self.download_btn = QPushButton('Download and install…')
        self.download_btn.setEnabled(False)
        self.download_btn.clicked.connect(self.install)
        self.rollback_btn = QPushButton('Roll back to previous bundle')
        self.rollback_btn.clicked.connect(self.rollback)
        actions.addWidget(self.download_btn)
        actions.addWidget(self.rollback_btn)
        actions.addStretch(1)
        v.addLayout(actions)
        self._load_schedule()
        self._refresh_rollback()
        if os.environ.get('AIME_GUI_NOSINGLE') != '1':
            QTimer.singleShot(1200, self.maybe_auto)

    def _cfg(self):
        import aime_gui
        try:
            return aime_gui.read_cfg()
        except Exception:
            return {}

    def _write(self, cfg):
        import aime_gui
        aime_gui.write_cfg(cfg)

    def _load_schedule(self):
        settings = load_update_settings(self._cfg())
        index = self.schedule.findData(settings['schedule'])
        self.schedule.blockSignals(True)
        self.schedule.setCurrentIndex(index if index >= 0 else 0)
        self.schedule.blockSignals(False)

    def _save_schedule(self):
        cfg = save_update_settings(self._cfg(), schedule=self.schedule.currentData() or 'manual')
        self._write(cfg)

    def maybe_auto(self):
        settings = load_update_settings(self._cfg())
        if auto_due(settings['schedule'], settings['lastCheck'], time.time()):
            self.check(True)

    def check(self, automatic):
        if self._worker and self._worker.isRunning():
            return
        self.check_btn.setEnabled(False)
        self.status.setText('Checking for an update…')
        self._worker = _CheckThread(self.version)
        self._worker.done.connect(lambda result, err: self._checked(result, err, automatic))
        self._worker.start()

    def _checked(self, result, err, automatic):
        self.check_btn.setEnabled(True)
        cfg = save_update_settings(self._cfg(), last_check=time.time())
        self._write(cfg)
        self.info = result if isinstance(result, dict) else {}
        if err and not self.info.get('message'):
            self.status.setText(OFFLINE)
            self.download_btn.setEnabled(False)
            return
        self.status.setText(self.info.get('message') or OFFLINE)
        self.notes.setPlainText(self.info.get('notes') or '')
        self.download_btn.setEnabled(bool(self.info.get('newer')) and not self.info.get('offline'))
        if not automatic and self.info.get('offline'):
            QMessageBox.information(self, 'AIME', OFFLINE)

    def install(self):
        info = self.info or {}
        if not info.get('newer'):
            return
        if QMessageBox.question(self, 'AIME', 'Download and install %s for this user? The previous bundle is kept so you can roll back. This does not use root.' % (info.get('latest') or 'the update')) != QMessageBox.StandardButton.Yes:
            return
        try:
            if info.get('source') == 'flatpak':
                plan = prepare_remote_install(info)
            else:
                from userdata import data_dir
                plan = prepare_github_install(info, data_dir())
        except Offline:
            self.status.setText(OFFLINE)
            QMessageBox.warning(self, 'AIME', OFFLINE)
            return
        except Exception as exc:
            QMessageBox.warning(self, 'AIME', str(exc)[:400])
            return
        if not command_is_user_level(plan['argv']):
            QMessageBox.warning(self, 'AIME', 'AIME will not install an update with root.')
            return
        try:
            out = subprocess.run(host_flatpak_argv(plan['argv']), capture_output=True, text=True, timeout=600)
        except (OSError, subprocess.TimeoutExpired) as exc:
            QMessageBox.warning(self, 'AIME', str(exc)[:400])
            return
        text = ((out.stdout or '') + '\n' + (out.stderr or '')).strip()
        if out.returncode != 0:
            QMessageBox.warning(self, 'AIME', (text or 'Flatpak did not install the update.')[:500])
            return
        how = 'sha256' if plan.get('verified') == 'sha256' else 'the Flatpak signature'
        msg = 'Installed %s after checking %s. Restart AIME to use it.' % (info.get('latest') or 'the update', how)
        self.status.setText(msg)
        QMessageBox.information(self, 'AIME', msg)
        self._refresh_rollback()

    def _previous_bundle(self):
        from userdata import data_dir
        path = os.path.join(data_dir(), 'updates', 'previous.flatpak')
        return path if os.path.isfile(path) else ''

    def _refresh_rollback(self):
        self.rollback_btn.setEnabled(bool(self._previous_bundle()))

    def rollback(self):
        path = self._previous_bundle()
        if not path:
            QMessageBox.information(self, 'AIME', 'There is no previous bundle to roll back to.')
            return
        argv = ['flatpak', 'install', '--user', '--noninteractive', path]
        if not command_is_user_level(argv):
            return
        if QMessageBox.question(self, 'AIME', 'Install the previous bundle again? This does not use root.') != QMessageBox.StandardButton.Yes:
            return
        try:
            out = subprocess.run(host_flatpak_argv(argv), capture_output=True, text=True, timeout=600)
        except (OSError, subprocess.TimeoutExpired) as exc:
            QMessageBox.warning(self, 'AIME', str(exc)[:400])
            return
        if out.returncode != 0:
            QMessageBox.warning(self, 'AIME', ((out.stdout or '') + (out.stderr or ''))[:500] or 'Rollback did not finish.')
            return
        msg = 'The previous bundle is installed. Restart AIME to use it.'
        self.status.setText(msg)
        QMessageBox.information(self, 'AIME', msg)
