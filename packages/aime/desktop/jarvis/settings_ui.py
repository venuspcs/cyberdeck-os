"""Detailed JARVIS settings (only built while JARVIS Mode is on). Everything saves to config.json immediately and applies live."""
import glob, os, shutil, subprocess
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QGroupBox, QHBoxLayout, QKeySequenceEdit, QLabel, QLineEdit, QPushButton, QSizePolicy, QSlider, QSpinBox, QVBoxLayout, QWidget)
from PyQt6.QtGui import QKeySequence
from disclose import wrap_box
from . import cfg
from . import theme as theme_mod
from .theme import wrap_label
from .captions import POSITIONS
from .eyes_activate import DEFAULT_HOTKEY, DEFAULT_PHRASE, accept_eyes_hotkey

VOICE_DIR = os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.join(os.path.expanduser('~'), '.local', 'share'), 'aime', 'voices')


def mic_devices():
    out = ['default']
    if shutil.which('pactl'):
        try:
            for ln in subprocess.run(['pactl', 'list', 'short', 'sources'], capture_output=True, text=True, timeout=3).stdout.splitlines():
                n = ln.split('\t')[1] if '\t' in ln else ''
                if n and not n.endswith('.monitor'): out.append(n)
        except Exception: pass
    return out


def voices():
    try:
        from local_ai.storage import source_map
        folder = source_map()['voices']
    except Exception:
        folder = VOICE_DIR
    return sorted(os.path.basename(p)[:-5] for p in glob.glob(os.path.join(folder, '*.onnx')))



def key_edit(seq, on_change):
    """Shortcut recorder: a single key with no modifier (F9, Pause, Insert…) or one combo; finishes on the first key press."""
    e = QKeySequenceEdit(QKeySequence(seq))
    if hasattr(e, 'setMaximumSequenceLength'): e.setMaximumSequenceLength(1)
    if hasattr(e, 'setClearButtonEnabled'): e.setClearButtonEnabled(True)
    e.keySequenceChanged.connect(lambda s: on_change(s.toString(QKeySequence.SequenceFormat.PortableText)))
    return e

class JarvisSettings(QWidget):
    def __init__(self, rt):
        super().__init__(); self.rt = rt; j = rt.j; v = QVBoxLayout(self); v.setContentsMargins(0, 0, 0, 0)
        def chk(text, path, tip=''):
            row = QWidget(); h = QHBoxLayout(row); h.setContentsMargins(0, 0, 0, 0)
            c = QCheckBox(); d = j
            for k in path.split('.'): d = d[k]
            c.setChecked(bool(d)); c.toggled.connect(lambda on, p=path: self.put(p, on)); c.setToolTip(tip or text)
            lab = QLabel(text); lab.setWordWrap(True); lab.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
            h.addWidget(c, 0); h.addWidget(lab, 1); row.setMinimumWidth(0); return row
        # ---- look
        g = QGroupBox('Look'); f = QFormLayout(g); f.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows); f.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        f.addRow('', chk('HUD theme (near-black, cyan, pixel headings)', 'features.theme')); f.addRow('', chk('Orb', 'features.orb'))
        self.style = QComboBox(); self.style.addItems(['dots', 'rings']); self.style.setCurrentText(j['orb']['style']); self.style.currentTextChanged.connect(lambda s: self.put('orb.style', s)); f.addRow('Orb style', self.style)
        self.size = QSlider(Qt.Orientation.Horizontal); self.size.setRange(96, 260); self.size.setValue(j['orb']['size']); self.size.valueChanged.connect(lambda n: self.put('orb.size', n)); f.addRow('Orb size', self.size)
        f.addRow('', chk('High contrast', 'a11y.highContrast', 'White-on-black, thick borders, yellow focus ring'))
        f.addRow('', chk('Reduced motion (static orb, no animation)', 'a11y.reducedMotion'))
        f.addRow('', chk('Mini window available', 'features.mini'))
        f.addRow('', chk('Mini window stays on top of other windows', 'mini.alwaysOnTop', 'Off by default. Never steals focus either way.'))
        row = QHBoxLayout(); b = QPushButton('Show / hide mini window'); b.clicked.connect(rt.toggle_mini); row.addWidget(b); row.addStretch(1); f.addRow(row)
        self.theme_pick = QComboBox(); self.refill_themes(); self.theme_pick.currentTextChanged.connect(self.on_theme_pick); f.addRow('Theme', self.theme_pick)
        row = QHBoxLayout(); bnew = QPushButton('New theme…'); bnew.clicked.connect(self.new_theme); bdel = QPushButton('Delete theme'); bdel.clicked.connect(self.delete_theme); row.addWidget(bnew); row.addWidget(bdel); row.addStretch(1); f.addRow(row)
        k = wrap_label('Keys: Ctrl+1…7 switch pages, F6 mini window, Tab / Shift+Tab move focus, Esc hides the mini window. Eyes and hands: Meta+E (change it below; it cannot be Meta+Space).', 'dim'); f.addRow(k); v.addWidget(wrap_box(g))
        # ---- captions
        g = QGroupBox('Captions (subtitles of everything AIME says)'); f = QFormLayout(g); f.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows); f.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        f.addRow('', chk('Show captions', 'captions.enabled')); f.addRow('', chk('Always on while AIME\'s voice is muted', 'captions.autoWhenMuted'))
        self.csize = QSpinBox(); self.csize.setRange(12, 56); self.csize.setSuffix(' px'); self.csize.setValue(j['captions']['size']); self.csize.valueChanged.connect(lambda n: self.put('captions.size', n)); f.addRow('Text size', self.csize)
        self.cpos = QComboBox(); self.cpos.addItems(POSITIONS); self.cpos.setCurrentText(j['captions']['position']); self.cpos.currentTextChanged.connect(lambda s: self.put('captions.position', s)); f.addRow('Position', self.cpos)
        self.ccon = QComboBox(); self.ccon.addItems(['normal', 'high', 'inverted']); self.ccon.setCurrentText(j['captions']['contrast']); self.ccon.currentTextChanged.connect(lambda s: self.put('captions.contrast', s)); f.addRow('Contrast', self.ccon)
        row = QHBoxLayout(); b = QPushButton('Preview'); b.clicked.connect(lambda: rt.captions_preview()); row.addWidget(b); row.addStretch(1); f.addRow(row); v.addWidget(wrap_box(g))
        # ---- voice
        g = QGroupBox('Voice'); f = QFormLayout(g); f.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows); f.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow); self.voice_note = wrap_label('', 'dim'); f.addRow(self.voice_note)
        self.voice_chk = QCheckBox('Voice (AIME hears and speaks)'); self.voice_chk.setChecked(bool(j['features']['voice'])); self.voice_chk.toggled.connect(self.on_voice); f.addRow('', self.voice_chk)
        self.vsel = QComboBox(); self.fill_voices(); self.vsel.activated.connect(self.on_voice_pick); f.addRow('Voice', self.vsel)
        row = QHBoxLayout(); self.b_test = QPushButton('Test voice'); self.b_test.clicked.connect(rt.test_voice); self.b_inst = QPushButton('Install / repair voice components…'); self.b_inst.clicked.connect(self.install_clicked); row.addWidget(self.b_test); row.addWidget(self.b_inst); row.addStretch(1); f.addRow('', row)
        self.speed = QSlider(Qt.Orientation.Horizontal); self.speed.setRange(60, 160); self.speed.setValue(int(j['voice']['speed'] * 100)); self.speed.valueChanged.connect(lambda n: self.put('voice.speed', n / 100)); f.addRow('Speed', self.speed)
        self.vol = QSlider(Qt.Orientation.Horizontal); self.vol.setRange(0, 100); self.vol.setValue(int(j['voice']['volume'] * 100)); self.vol.valueChanged.connect(lambda n: self.put('voice.volume', n / 100)); f.addRow('Volume', self.vol)
        self.ptt = key_edit(j['voice']['pttHotkey'], lambda s: self.put('voice.pttHotkey', s)); f.addRow('Talk hotkey (one key or a combo, e.g. Meta+Space or F9; press to talk, press again to stop)', self.ptt)
        self.txt = key_edit(j['voice']['textHotkey'], lambda s: self.put('voice.textHotkey', s)); f.addRow('Type-to-AIME hotkey', self.txt)
        self.mic = QComboBox(); self.mic.addItems(mic_devices()); self.mic.setCurrentText(j['voice']['micDevice']) ; self.mic.currentTextChanged.connect(lambda s: self.put('voice.micDevice', s)); f.addRow('Microphone', self.mic)
        self.gain = QComboBox(); self.gain.addItem('Auto (turn a loud mic down)', 'auto'); self.gain.addItem('Hot mic (much quieter)', '0.1'); self.gain.addItem('Normal', '1'); self.gain.addItem('Louder', '2')
        cur = str(j['voice'].get('micGain', 'auto')); idx = max(0, self.gain.findData(cur)); self.gain.setCurrentIndex(idx)
        self.gain.currentIndexChanged.connect(lambda i: self.put('voice.micGain', self.gain.itemData(i))); f.addRow('Microphone gain', self.gain)
        self.stt = QComboBox(); self.stt.addItems(['tiny.en (fastest)', 'base.en (more accurate)']); self.stt.setCurrentIndex(0 if j['voice']['sttModel'] == 'tiny.en' else 1); self.stt.currentIndexChanged.connect(lambda i: self.put('voice.sttModel', ['tiny.en', 'base.en'][i])); f.addRow('Speech recognition', self.stt)
        f.addRow('', chk('Barge-in: stop talking when I start speaking (use a headset for best results)', 'voice.bargeIn'))
        self.wake_chk = QCheckBox(); self.wake_chk.setChecked(bool(j['features']['wake'])); self.wake_chk.toggled.connect(self.on_wake)
        wake = QWidget(); wh = QHBoxLayout(wake); wh.setContentsMargins(0, 0, 0, 0)
        wl = QLabel('Wake word: answer when I say “Amy” / “AIME” (offline; the microphone stays open while it is on)'); wl.setWordWrap(True); wl.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
        wh.addWidget(self.wake_chk); wh.addWidget(wl, 1); f.addRow('', wake)
        self.weng = QComboBox(); self.weng.addItems(['AIME / “Amy” (whisper keyword spotting)', 'Hey Jarvis (openWakeWord)']); self.weng.setCurrentIndex(0 if j['voice']['wakeEngine'] == 'whisper' else 1)
        self.weng.currentIndexChanged.connect(lambda i: self.put('voice.wakeEngine', ['whisper', 'openwakeword'][i])); f.addRow('Wake word type', self.weng)
        w = wrap_label('AIME is pronounced “Amy” (/ˈeɪmi/): say “Amy” or “AIME”. Speech output says Amy wherever the text says AIME. A trained openWakeWord model for “Amy” does not exist yet, so the default listens with whisper-tiny on detected speech only.', 'dim'); f.addRow(w); v.addWidget(wrap_box(g))
        # ---- vision / control
        g = QGroupBox('Eyes and hands'); f = QFormLayout(g); f.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows); f.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        self.vis_chk = QCheckBox('Screen vision on request (“look at my screen”)'); self.vis_chk.setChecked(bool(j['features']['vision'])); self.vis_chk.toggled.connect(lambda on: self.rt.set_vision_feature(on)); f.addRow('', self.vis_chk)
        f.addRow(wrap_label('A small local vision model (through Ollama) describes a screenshot only when you ask. If none is installed, AIME suggests one in the chat and downloads it only after you reply “download”. Nothing leaves this computer.', 'dim'))
        self.region = QComboBox(); self.region.addItems(['Whole screen', 'Active window', 'Ask me each time (drag a region)', 'Saved region']); self.region.setCurrentIndex(self.region_index()); self.region.activated.connect(self.on_region); f.addRow('What it sees', self.region)
        row = QHBoxLayout(); b1 = QPushButton('Choose region now…'); b1.clicked.connect(self.choose_region); b2 = QPushButton('Look now'); b2.clicked.connect(self.rt.look_now); b3 = QPushButton('Check vision model'); b3.clicked.connect(lambda: self.rt.eyes_ctl().look_plan()); [row.addWidget(b) for b in (b1, b2, b3)]; row.addStretch(1); f.addRow('', row)
        f.addRow('', chk('Keep screenshots after describing them (default: delete right away)', 'vision.keep'))
        self.ctl_chk = QCheckBox('Mouse and keyboard control (off by default)'); self.ctl_chk.setChecked(bool(j['features']['control'])); self.ctl_chk.toggled.connect(self.on_control); self.ctl_chk.setToolTip('Every action is shown and needs your approval first. Never root. Logged.'); f.addRow('', self.ctl_chk)
        self.ctl_note = wrap_label('', 'dim'); f.addRow(self.ctl_note)
        self.eyes_key = key_edit((j.get('vision') or {}).get('hotkey') or DEFAULT_HOTKEY, self.on_eyes_key)
        f.addRow(f'Activation hotkey (default {DEFAULT_HOTKEY}; cannot be Meta+Space)', self.eyes_key)
        self.eyes_phrase = QLineEdit((j.get('vision') or {}).get('voicePhrase') or DEFAULT_PHRASE)
        self.eyes_phrase.editingFinished.connect(self.on_eyes_phrase)
        f.addRow('Voice phrase to turn eyes on', self.eyes_phrase)
        n = wrap_label(f'Screenshots are only taken when you ask, and the “LOOKING AT SCREEN” marker shows while one is taken. Press {DEFAULT_HOTKEY} or say “{DEFAULT_PHRASE}” to turn eyes on. Hands stay off until you tick mouse and keyboard control. Control: type “do: click 400,300”, “do: type hello”, “do: press ctrl+s” or “do: scroll down 3” in the chat; each action opens an approval window (Deny is the default) and is written to the user data folder control.log.', 'dim'); f.addRow(n); v.addWidget(wrap_box(g))
        self.refresh_notes()
        self.setMinimumWidth(0)
        for combo in self.findChildren(QComboBox):
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(10); combo.setMinimumWidth(0)

    def fill_voices(self):
        from .voice import deps as vd
        have = vd.installed_voices(); self.vsel.clear(); self.vsel.addItems(have or ['(none installed)'])
        for n in vd.VOICE_CATALOG:
            if n not in have: self.vsel.addItem(f'⬇ download {n} (~{vd.VOICE_CATALOG[n]["mb"]} MB)', n)
        cur = self.rt.j['voice']['voice'] or (have[0] if have else '')
        if cur in have: self.vsel.setCurrentText(cur)

    def on_voice_pick(self, i):
        n = self.vsel.itemData(i)
        if n:                                                # a voice that is not installed yet: ask first
            if self.rt.ensure_voice(voice=n): self.put('voice.voice', n); self.fill_voices()
            else: self.fill_voices()
        elif not self.vsel.currentText().startswith('('): self.put('voice.voice', self.vsel.currentText())

    def on_voice(self, on):
        ok = self.rt.set_voice_feature(on)
        if not ok: self.voice_chk.blockSignals(True); self.voice_chk.setChecked(False); self.voice_chk.blockSignals(False)
        self.wake_chk.setEnabled(self.voice_chk.isChecked()); self.fill_voices(); self.refresh_notes()

    def on_wake(self, on):
        if on and not self.rt.ensure_voice(): self.wake_chk.blockSignals(True); self.wake_chk.setChecked(False); self.wake_chk.blockSignals(False); return
        self.put('features.wake', on)

    def region_index(self):
        r = self.rt.j['vision']['region']; return 0 if r == 'full' else 1 if r == 'active' else 2 if r == 'ask' else 3

    def on_region(self, i):
        if i == 3 and not self.rt.j['vision']['region'][:1].isdigit(): self.choose_region(); return
        self.put('vision.region', ['full', 'active', 'ask', self.rt.j['vision']['region']][i])

    def choose_region(self):
        from .eyes import capture, ui
        try: p = capture.grab()
        except Exception as e: self.rt.main.statusBar().showMessage(f'Cannot take a screenshot: {e}', 8000); return
        r = ui.RegionPicker(p).pick(); capture.wipe(p)
        if r: self.put('vision.region', ','.join(str(x) for x in r)); self.region.setCurrentIndex(3)
        else: self.region.setCurrentIndex(self.region_index())

    def on_control(self, on):
        if self.rt.set_control_feature(on): self.refresh_notes()
        else: self.ctl_chk.blockSignals(True); self.ctl_chk.setChecked(False); self.ctl_chk.blockSignals(False)

    def install_clicked(self):
        from .voice import deps as vd
        steps = vd.plan(stt=['tiny.en', 'base.en'])
        if not steps: self.voice_note.setText('Everything is installed.'); return
        self.rt.ensure_voice(); self.fill_voices(); self.refresh_notes()

    def refresh_notes(self):
        from .eyes import control, capture
        b, note = control.backend(); self.ctl_note.setText(f'Input tool: {b or "none found"} — {note}. Screenshot tool: {capture.backend() or "none found"}.')
        from .voice import deps as vd
        st = vd.status(); miss = vd.plan(stt=[self.rt.j['voice']['sttModel']])
        self.voice_note.setText('Voice components: ' + ('installed (speech output: Piper, hearing: whisper.cpp, VAD: Silero).' if not miss else 'not installed yet. Turn Voice on and you will be asked before anything is downloaded (about ' + str(sum(s['mb'] for s in miss)) + ' MB, no root).') + ('' if st['recorder'] and st['player'] else '  Needs parecord/pw-record and paplay.'))
        self.wake_chk.setEnabled(self.voice_chk.isChecked())

    def refill_themes(self):
        j = self.rt.j
        self.theme_pick.blockSignals(True)
        self.theme_pick.clear()
        self.theme_pick.addItem('Jarvis')
        for name in theme_mod.PRESETS: self.theme_pick.addItem(name)
        for name in sorted((j.get('customThemes') or {})):
            self.theme_pick.addItem(name)
        current = j.get('themeName') or 'Jarvis'
        if self.theme_pick.findText(current) < 0:
            current = 'Jarvis'
        self.theme_pick.setCurrentText(current)
        self.theme_pick.blockSignals(False)

    def on_theme_pick(self, name):
        if name:
            self.put('themeName', name)

    def delete_theme(self):
        name = self.theme_pick.currentText()
        if not name or name == 'Jarvis':
            return
        themes = dict(self.rt.j.get('customThemes') or {})
        themes.pop(name, None)
        self.rt.j['customThemes'] = themes
        self.rt.j['themeName'] = 'Jarvis'
        cfg.save(self.rt.j)
        self.refill_themes()
        self.rt.apply_config('themeName')

    def new_theme(self):
        d = QDialog(self)
        d.setWindowTitle('New theme')
        form = QFormLayout(d)
        name = QLineEdit()
        name.setPlaceholderText('Name')
        bg = QLineEdit('#101820')
        accent = QLineEdit('#ff8800')
        text = QLineEdit('#f4f7f8')
        head = QLineEdit('VT323')
        body = QLineEdit('Noto Sans')
        size = QSpinBox()
        size.setRange(12, 28)
        size.setValue(16)

        def pick(edit):
            color = QColorDialog.getColor(parent=d)
            if color.isValid():
                edit.setText(color.name())

        form.addRow('Name', name)
        for label, edit in (('Background', bg), ('Accent', accent), ('Text', text)):
            row = QHBoxLayout()
            row.addWidget(edit, 1)
            button = QPushButton('Pick')
            button.clicked.connect(lambda _=False, e=edit: pick(e))
            row.addWidget(button)
            form.addRow(label, row)
        form.addRow('Heading font', head)
        form.addRow('Body font', body)
        form.addRow('Text size', size)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        form.addRow(buttons)
        buttons.accepted.connect(d.accept)
        buttons.rejected.connect(d.reject)
        if not d.exec():
            return
        try:
            theme_mod.store_custom_theme(
                self.rt.j, name.text(),
                {'bg': bg.text(), 'accent': accent.text(), 'text': text.text()},
                head.text(), body.text(), size.value())
        except ValueError as err:
            self.rt.notice(str(err))
            return
        cfg.save(self.rt.j)
        self.refill_themes()
        self.rt.apply_config('themeName')

    def on_eyes_key(self, seq):
        chosen = accept_eyes_hotkey(seq, self.rt.j['voice'].get('pttHotkey'))
        if seq and not chosen:
            self.rt.notice('That key clashes with the talk key (Meta+Space). Pick another letter.')
            self.eyes_key.blockSignals(True)
            self.eyes_key.setKeySequence(QKeySequence((self.rt.j.get('vision') or {}).get('hotkey') or DEFAULT_HOTKEY))
            self.eyes_key.blockSignals(False)
            return
        self.put('vision.hotkey', chosen or DEFAULT_HOTKEY)

    def on_eyes_phrase(self):
        text = self.eyes_phrase.text().strip() or DEFAULT_PHRASE
        self.eyes_phrase.setText(text)
        self.put('vision.voicePhrase', text)

    def put(self, path, val):
        cfg.set_path(self.rt.j, path, val); self.rt.apply_config(path)
