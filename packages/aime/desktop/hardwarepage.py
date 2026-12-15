"""AIME 2.8.0 Hardware tab: boards (Arduino/ESP tools, firmware backup), live GPU panel, drive speed test,
Repair mode (read-only checks + repair tools), GPU compute setup, Ollama, LAN web chat, Ask Cyberdeck and VS Code (Copilot replacement)."""
import json
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QLabel, QPushButton, QPlainTextEdit, QLineEdit,
                             QComboBox, QMessageBox, QScrollArea, QFileDialog, QApplication)
import copyable


def gpu_text(gpus):
    if not gpus: return 'No GPU readings on this machine.'
    out = []
    for g in gpus:
        bits = [g.get('name', '?')]
        if g.get('tempC'): bits.append('%s°C' % g['tempC'])
        if 'usePct' in g: bits.append('busy %s%%' % g.get('usePct', 0))
        if g.get('memTotalMiB'): bits.append('memory %s / %s MiB' % (g.get('memUsedMiB', 0), g['memTotalMiB']))
        if g.get('powerW'): bits.append('%.0f W' % g['powerW'])
        if g.get('fanPct'): bits.append('fan %s%%' % g['fanPct'])
        if g.get('clockMHz'): bits.append('%s MHz' % g['clockMHz'])
        out.append(', '.join(bits))
    return '\n'.join(out)


def speed_text(r):
    s = 'Write %s MB/s, read %s MB/s, random 4K reads %s per second (%s)' % (r.get('writeMBs'), r.get('readMBs'), r.get('random4kIOPS'), r.get('dir'))
    return s + ('. ' + r['note'] if r.get('note') else '')


class HardwarePage(QWidget):
    def __init__(self, main, http, bg):
        super().__init__(); self.main, self.http, self.bg = main, http, bg
        outer = QVBoxLayout(self); sc = QScrollArea(); sc.setWidgetResizable(True); outer.addWidget(sc); body = QWidget(); v = QVBoxLayout(body); sc.setWidget(body)
        self.out = QPlainTextEdit(); self.out.setReadOnly(True); self.out.setMaximumHeight(260); self.out.setPlaceholderText('Results show here. You can select and copy them.')

        g = QGroupBox('Boards (Arduino, ESP32, Pico)'); gv = QVBoxLayout(g); self.boards = QLabel('Press Scan.'); self.boards.setWordWrap(True); gv.addWidget(self.boards)
        row = QHBoxLayout(); b = QPushButton('Scan USB'); b.clicked.connect(self.scan); row.addWidget(b); self.tool = QComboBox(); row.addWidget(self.tool, 1); b = QPushButton('Install tool…'); b.clicked.connect(self.install); row.addWidget(b)
        self.port = QComboBox(); row.addWidget(self.port); b = QPushButton('Back up firmware…'); b.clicked.connect(self.backup); row.addWidget(b); gv.addLayout(row)
        gv.addWidget(QLabel('AIME only backs up firmware. It never flashes a board on its own.')); v.addWidget(g)

        g = QGroupBox('GPU (live)'); gv = QVBoxLayout(g); self.gpu = QLabel('…'); gv.addWidget(self.gpu); row = QHBoxLayout()
        b = QPushButton('Set up GPU compute (CUDA / ROCm)…'); b.clicked.connect(self.compute); row.addWidget(b); row.addStretch(1); gv.addLayout(row); v.addWidget(g)
        self.timer = QTimer(self); self.timer.timeout.connect(self.gpu_tick)

        g = QGroupBox('Drive speed test'); gv = QHBoxLayout(g); self.speed_dir = QLineEdit(); self.speed_dir.setPlaceholderText('Folder on the drive to test (blank = AIME save folder)'); gv.addWidget(self.speed_dir, 1)
        b = QPushButton('Pick…'); b.clicked.connect(lambda: self.speed_dir.setText(QFileDialog.getExistingDirectory(self, 'Folder on the drive to test') or self.speed_dir.text())); gv.addWidget(b)
        b = QPushButton('Test speed'); b.clicked.connect(self.speed); gv.addWidget(b); v.addWidget(g)

        g = QGroupBox('Repair mode'); gv = QHBoxLayout(g); b = QPushButton('Run checks'); b.clicked.connect(self.repair); gv.addWidget(b)
        self.rtool = QComboBox(); self.rtool.addItems(['gparted', 'testdisk', 'boot-repair', 'gnome-disks', 'cyberdeck-boot-repair']); gv.addWidget(self.rtool); b = QPushButton('Open tool'); b.clicked.connect(self.open_tool); gv.addWidget(b); gv.addStretch(1); self.repair_box = g; g.setVisible(False); v.addWidget(g)   # 2.8.3: shown only on a live boot

        g = QGroupBox('Ollama'); gv = QHBoxLayout(g); b = QPushButton('Check Ollama'); b.clicked.connect(self.ollama); gv.addWidget(b); gv.addStretch(1); v.addWidget(g)

        g = QGroupBox('LAN web chat (phones and other computers on your network)'); gv = QVBoxLayout(g); lrow = QHBoxLayout(); gv.addLayout(lrow); self.pin = QLineEdit(); self.pin.setPlaceholderText('PIN, 6-12 digits'); self.pin.setEchoMode(QLineEdit.EchoMode.Password); lrow.addWidget(self.pin)
        b = QPushButton('Turn on'); b.clicked.connect(lambda: self.lan(True)); lrow.addWidget(b); b = QPushButton('Turn off'); b.clicked.connect(lambda: self.lan(False)); lrow.addWidget(b); self.lan_state = QLabel(''); lrow.addWidget(self.lan_state, 1); 
        self.fw = QWidget(); fv = QVBoxLayout(self.fw); fv.setContentsMargins(0, 0, 0, 0)
        self.fw_note = QLabel('Phones and other computers need this firewall rule once (run it in a terminal, then they can open the address above). Skip it if you do not use a firewall.'); self.fw_note.setWordWrap(True); fv.addWidget(self.fw_note)
        frow = QHBoxLayout(); self.fw_line = QLineEdit(); self.fw_line.setReadOnly(True); frow.addWidget(self.fw_line, 1); b = QPushButton('Copy'); b.clicked.connect(lambda: QApplication.clipboard().setText(self.fw_line.text())); frow.addWidget(b); fv.addLayout(frow)
        self.fw.hide(); gv.addWidget(self.fw); v.addWidget(g)

        g = QGroupBox('Ask Cyberdeck (the manual and man pages)'); gv = QHBoxLayout(g); self.ask_q = QLineEdit(); self.ask_q.setPlaceholderText('e.g. how do I repair the boot loader?'); gv.addWidget(self.ask_q, 1); b = QPushButton('Ask'); b.clicked.connect(self.ask); gv.addWidget(b); v.addWidget(g)

        g = QGroupBox('Use AIME in VS Code instead of Copilot'); gv = QHBoxLayout(g); b = QPushButton('Show the settings…'); b.clicked.connect(self.vscode); gv.addWidget(b); gv.addStretch(1); v.addWidget(g)
        if hasattr(main, 'run_bg_http'):   # 2.8.5: Extras (add-ons downloaded in the app)
            from extraspage import ExtrasBox
            self.extras = ExtrasBox(main); v.addWidget(self.extras)
        v.addWidget(self.out); v.addStretch(1)
        copyable.install(self)

    def show_fw(self, r):
        '''2.8.3: show the copyable ufw line (hidden when ufw is off or no private network is found).'''
        fw = (r or {}).get('firewall') or {}; lines = fw.get('lines') or []
        if not lines or fw.get('ufw') == 'inactive': self.fw.hide(); return
        self.fw_line.setText('  ;  '.join(lines) if len(lines) > 1 else lines[0]); self.fw_line.setCursorPosition(0)
        self.fw_note.setText('Phones and other computers need this firewall rule once (run it in a terminal, then they can open the address above).' + ('' if fw.get('ufw') == 'active' else ' AIME could not tell whether ufw is on; skip this if you do not use it.'))
        self.fw.show()

    def set_live(self, r, e=None):
        '''2.8.3: Repair mode is only for a live boot (rescue USB); hidden on an installed system or when AIME cannot tell.'''
        self.repair_box.setVisible(bool(not e and isinstance(r, dict) and r.get('live')))

    def show_lan(self, r, e=None):
        '''2.8.3: On/Off from the saved setting plus what is really listening; says when a PIN is set (never shows it).'''
        if e or not isinstance(r, dict): self.lan_state.setText(''); return
        pin = 'PIN is set' if r.get('hasPin') else 'no PIN yet'
        if r.get('running'): s = 'On: ' + ', '.join(r.get('urls') or []) + '  (' + pin + ')'
        elif r.get('enabled'): s = 'On, starting… (' + pin + ')' + ((' ' + r['startError']) if r.get('startError') else '')
        else: s = 'Off  (' + pin + ')'
        self.lan_state.setText(s); self.lan_state.setWordWrap(True)
        self.pin.setPlaceholderText('PIN is set; type a new one to change it' if r.get('hasPin') else 'PIN, 6-12 digits')
        self.show_fw(r)

    def say(self, t): self.out.setPlainText(str(t))
    def call(self, method, path, body=None, timeout=30, done=None):
        self.say('Working…')
        self.bg(lambda: self.http(method, path, body, timeout=timeout), lambda r, e: self.say('Failed: %s' % e) if e else (done(r) if done else self.say(json.dumps(r, indent=1))))

    def showEvent(self, ev):
        super().showEvent(ev); self.gpu_tick(); self.timer.start(2000)
        self.bg(lambda: self.http('GET', '/api/hardware/live', timeout=8), self.set_live)
        self.bg(lambda: self.http('GET', '/api/lanchat'), self.show_lan)
    def hideEvent(self, ev): super().hideEvent(ev); self.timer.stop()
    def gpu_tick(self): self.bg(lambda: self.http('GET', '/api/hardware/gpu', timeout=8), lambda r, e: self.gpu.setText('GPU reading failed: %s' % e if e else gpu_text(r.get('gpus'))))

    def scan(self):
        def done(r):
            self._boards = r.get('boards') or []
            self.boards.setText('\n'.join('%s  %s %s (%s)' % (b['kind'], b.get('maker', ''), b.get('product', ''), b['usb']) for b in self._boards) or 'No boards found. Plug one in by USB and press Scan.')
            self.tool.clear(); self._tools = r.get('tools') or []
            for t in self._tools: self.tool.addItem(('✓ ' if t['installed'] else '') + t['name'], t['id'])
            self.port.clear(); self.port.addItems(r.get('ports') or [])
            self.say('Tools: ' + ', '.join('%s %s' % (t['name'], 'installed' if t['installed'] else ('not installed' + (' (run: %s)' % t['manual'] if t['manual'] else ''))) for t in self._tools))
        self.call('GET', '/api/hardware/boards', done=done)

    def install(self):
        tid = self.tool.currentData()
        if tid and QMessageBox.question(self, 'Install', 'Install %s for your user (no sudo)?' % self.tool.currentText()) == QMessageBox.StandardButton.Yes:
            self.call('POST', '/api/hardware/install', {'id': tid, 'consent': True}, timeout=700, done=lambda r: self.say(('Installed.\n' if r.get('ok') else 'Install failed.\n') + (r.get('out', '') + r.get('err', ''))[-3000:]))

    def backup(self):
        port = self.port.currentText(); boards = getattr(self, '_boards', [])
        if not port: self.say('Scan first, with the board plugged in.'); return
        esp = any(b.get('esp') for b in boards) and not any('Arduino' == b['kind'] for b in boards)
        if QMessageBox.question(self, 'Back up firmware', 'Read the firmware from %s (%s) and save a copy? Nothing is written to the board.' % (port, 'ESP' if esp else 'Arduino/AVR')) == QMessageBox.StandardButton.Yes:
            self.call('POST', '/api/hardware/backup', {'port': port, 'esp': esp, 'consent': True}, timeout=700, done=lambda r: self.say('Saved: ' + r.get('file') if r.get('file') else 'Backup failed: ' + (r.get('err') or r.get('error') or '')))

    def compute(self):
        self.call('GET', '/api/hardware/compute', done=lambda r: self.say('GPU: %s. CUDA compiler: %s. ROCm: %s.\n%s\n\n%s' % (r.get('vendor'), 'yes' if r.get('nvcc') else 'no', 'yes' if r.get('rocminfo') else 'no', '\n'.join(r.get('steps') or ['Nothing to install.']), r.get('note', ''))))

    def speed(self):
        self.call('POST', '/api/hardware/speed', {'dir': self.speed_dir.text().strip()}, timeout=400, done=lambda r: self.say(speed_text(r)))

    def repair(self):
        self.call('GET', '/api/hardware/repair', timeout=120, done=lambda r: self.say('\n\n'.join('== %s (%s)\n%s' % (c['name'], 'ok' if c['ok'] else 'could not run', c['out'].strip() or '(nothing)') for c in r.get('checks') or [])))
    def open_tool(self): self.call('POST', '/api/hardware/repair/open', {'tool': self.rtool.currentText()})
    def ollama(self):
        self.call('GET', '/api/ollama/status', done=lambda r: self.say(('Ollama %s is running.' % r['version'] if r.get('running') else 'Ollama is not running or not installed.') + (' Newer version: %s.' % r['latest'] if r.get('update') else '') + '\nInstall or update: ' + r.get('install', '') + '\n' + r.get('note', '')))
    def lan(self, on):
        body = {'enabled': on}
        if self.pin.text().strip(): body['pin'] = self.pin.text().strip()
        self.call('POST', '/api/lanchat', body, done=lambda r: (self.show_lan(r), self.say('LAN web chat is %s.' % ('on' if r.get('running') else 'off'))))
    def ask(self):
        q = self.ask_q.text().strip()
        if q: self.call('POST', '/api/cyberdeck/ask', {'question': q}, timeout=240, done=lambda r: self.say(r.get('answer', '') + ('\n\nSources:\n' + '\n'.join(r.get('sources') or []) if r.get('sources') else '')))
    def vscode(self):
        self.say(VSCODE_HELP)


VSCODE_HELP = """Use AIME (or its Ollama models) in VS Code instead of GitHub Copilot. Nothing leaves this computer.

1. In VS Code, install the "Continue" extension (or "Cline").
2. Continue: open its config (~/.continue/config.yaml) and add:

models:
  - name: AIME local
    provider: ollama
    model: qwen3:8b          # any model you have in Local AI
    apiBase: http://127.0.0.1:11434
    roles: [chat, edit, autocomplete]

3. Cline: pick "Ollama" as the provider and the same model.
4. Then you can remove the Copilot extension.
"""
