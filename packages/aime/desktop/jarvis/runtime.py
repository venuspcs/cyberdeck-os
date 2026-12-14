"""JARVIS Mode runtime: owns the themed two-pane window, orb, mini window and captions. Created only when the master toggle is on and
torn down completely (timers stopped, windows deleted, stylesheet cleared) when it is switched off."""
import os
from PyQt6.QtCore import QObject, QSize, Qt, QTimer
from PyQt6.QtGui import QAction, QKeySequence, QShortcut
import re
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QLabel, QListWidget, QStackedWidget, QVBoxLayout, QWidget
from . import cfg, kwin, theme
from .captions import CaptionOverlay
from .icons import IconButton
from .mini import MiniWindow, TITLE as MINI_TITLE
from .orb import OrbWidget
from .pages import MemoryPage, ModelsPage
from .text import speakable, spoken_summary, STOP_WORDS
from .voice import deps as vdeps

ORDER = [('chat', 'HOME'), ('about', 'ABOUT'), ('bots', 'BOTS'), ('hardware', 'HARDWARE'), ('jobs', 'JOBS'), ('library', 'LIBRARY'), ('tools', 'LOCAL AI'), ('memory', 'MEMORY'), ('models', 'MODELS'), ('peers', 'PEERS'), ('projects', 'PROJECTS'), ('settings', 'SETTINGS')]   # 2.0: Home, divider, then A-Z
SEP = '__divider__'


class Shell(QWidget):
    def sizeHint(self): return QSize(1100, 740)            # fixed, sane window size no matter what the pages ask for
    def minimumSizeHint(self): return QSize(820, 420)

    def __init__(self, rt, pages):
        super().__init__(); self.rt = rt; j = rt.j
        h = QHBoxLayout(self); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(0)
        side = QWidget(); side.setObjectName('side'); side.setFixedWidth(250); v = QVBoxLayout(side); v.setContentsMargins(14, 16, 14, 12); v.setSpacing(6)
        self.orb = OrbWidget(j['orb']['size'], j['orb']['style'], j['a11y']['reducedMotion']); self.orb.setVisible(j['features']['orb']); v.addWidget(self.orb, 0, Qt.AlignmentFlag.AlignHCenter)
        t = QLabel('AIME'); t.setObjectName('h1'); t.setAlignment(Qt.AlignmentFlag.AlignCenter); v.addWidget(t)
        self.state = QLabel('IDLE'); self.state.setObjectName('state'); self.state.setAlignment(Qt.AlignmentFlag.AlignCenter); v.addWidget(self.state)
        self.mic_dot = QLabel('● MIC LIVE'); self.mic_dot.setAlignment(Qt.AlignmentFlag.AlignCenter); self.mic_dot.setStyleSheet('color: #ff5c6c; font-weight: 600;'); self.mic_dot.setVisible(False); self.mic_dot.setAccessibleName('Microphone is live'); v.addWidget(self.mic_dot)
        self.eye_dot = QLabel('● LOOKING AT SCREEN'); self.eye_dot.setAlignment(Qt.AlignmentFlag.AlignCenter); self.eye_dot.setStyleSheet('color: #ff5c6c; font-weight: 600;'); self.eye_dot.setVisible(False); self.eye_dot.setAccessibleName('AIME is looking at the screen'); v.addWidget(self.eye_dot)
        self.ctl_dot = QLabel('✋ CONTROL ENABLED'); self.ctl_dot.setAlignment(Qt.AlignmentFlag.AlignCenter); self.ctl_dot.setStyleSheet('color: #ffb000; font-weight: 600;'); self.ctl_dot.setVisible(bool(j['features']['control'])); self.ctl_dot.setAccessibleName('Mouse and keyboard control is enabled'); v.addWidget(self.ctl_dot)
        self.nav = QListWidget(); self.nav.setObjectName('nav'); self.nav.setFocusPolicy(Qt.FocusPolicy.StrongFocus); self.nav.setAccessibleName('AIME pages'); v.addWidget(self.nav, 1)
        row = QHBoxLayout(); row.setSpacing(6)
        self.b_mic = IconButton('mic', 'Microphone (push-to-talk / listening)', self, True); self.b_spk = IconButton('speaker', 'Mute AIME\'s voice (captions turn on automatically)', self, True, 30)
        self.b_stop = IconButton('stop', 'Stop talking now (Esc)', self)
        self.b_mini = IconButton('mini', 'Show / hide the mini window (F6)', self); self.b_eye = IconButton('eye', 'Look at my screen (needs Screen vision on in Settings)', self); self.b_eye.setVisible(bool(j['features']['vision'])); self.b_spk.setChecked(bool(j['voice']['muted']))
        for b in (self.b_mic, self.b_stop, self.b_spk, self.b_eye, self.b_mini): row.addWidget(b)
        row.addStretch(1); v.addLayout(row); h.addWidget(side)
        self.stack = QStackedWidget(); h.addWidget(self.stack, 1)
        self.keys = []
        for k, label in ORDER:
            w = pages.get(k)
            if w is None: continue
            self.keys.append(k); self.stack.addWidget(w); self.nav.addItem(label); self.nav.item(self.nav.count() - 1).setToolTip(f'{label.title()}  (Ctrl+{len([x for x in self.keys if x != SEP])})')
            if k == 'chat' and len(self.keys) == 1:       # divider line under Home; it cannot be selected
                self.keys.append(SEP); self.nav.addItem('────────'); self.nav.item(self.nav.count() - 1).setFlags(Qt.ItemFlag.NoItemFlags)
        self.nav.currentRowChanged.connect(lambda i: self.stack.setCurrentWidget(pages[self.keys[i]]) if i >= 0 and self.keys[i] != SEP else None)
        self.stack.currentChanged.connect(self._clip_pages)
        self.nav.setCurrentRow(0)
        self._clip_pages()

    def _clip_pages(self, *_a):
        """Only the current page may be visible. Anything else paints at the top-left of this page."""
        cur = self.stack.currentWidget()
        pages = {self.stack.widget(i) for i in range(self.stack.count())}
        for w in pages:
            if w is cur: w.show()
            else: w.hide()
        for child in self.stack.findChildren(QWidget):
            if cur is not None and (child is cur or cur.isAncestorOf(child)): continue
            if child.parentWidget() is self.stack: child.hide()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if not hasattr(self, 'nav'): return
        side = 72 if self.height() < 720 else self.rt.j['orb']['size']
        if self.orb._side != side: self.orb.set_side(side)
        overflow = self.nav.verticalScrollBar().maximum() > 0
        self.nav.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn if overflow else Qt.ScrollBarPolicy.ScrollBarAsNeeded)

    def select(self, key):
        if key in self.keys: self.nav.setCurrentRow(self.keys.index(key))

    def current(self):
        k = self.keys[max(0, self.nav.currentRow())]
        return 'chat' if k == SEP else k

    def set_badge(self, key, extra):
        i = self.keys.index(key); self.nav.item(i).setText(dict(ORDER)[key] + extra)


class Runtime(QObject):
    def __init__(self, main):
        super().__init__(main); self.main = main; self.j = cfg.load(); self.attached = False; self.shell = None; self.mini = None; self.captions = None
        self.models_page = self.memory_page = None; self.state_name = 'idle'; self.busy = False; self.speaking = False; self.listening = False
        self.shortcuts = []; self.tray_action = None; self.ai_new = True; self._sp_len = 0
        self.voice = None; self.hotkeys = None; self.textbox = None; self.tts = False; self._spoke = 0; self._spoken_total = 0; self._barged = False; self.mic_live = False; self.eyes = None; self.eyes_busy = False
        theme.load_fonts()
        self.speak_timer = QTimer(self); self.speak_timer.setSingleShot(True); self.speak_timer.timeout.connect(self._stop_speaking)

    # ------------------------------------------------------------------ on / off
    def attach(self):
        m = self.main; app = QApplication.instance(); self.attached = True
        pages = {k: w for k, _, w in m.page_defs}
        for _ in range(m.tabs.count()): m.tabs.removeTab(0)
        self.models_page = ModelsPage(m); self.memory_page = MemoryPage(m); pages['models'] = self.models_page; pages['memory'] = self.memory_page
        self.shell = Shell(self, pages); m.takeCentralWidget(); m.setCentralWidget(self.shell); self.shell.show()
        # QStackedWidget hides every page except the current one. show() on the others
        # paints them at (0, 0) on top of the visible page (Projects fields over Local AI).
        current = self.shell.stack.currentWidget()
        for w in pages.values():
            if w is not current:
                w.hide()
        self.apply_theme()
        self.ensure_hotkeys()
        sh = self.shell
        sh.b_eye.clicked.connect(self.look_now); sh.b_mic.toggled.connect(self.set_listening); sh.b_spk.toggled.connect(self.set_muted); sh.b_mini.clicked.connect(self.toggle_mini); sh.b_stop.clicked.connect(self.stop_talking)
        sh.nav.currentRowChanged.connect(lambda _: m.save())
        for i, (k, _) in enumerate(ORDER):
            s = QShortcut(QKeySequence(f'Ctrl+{i + 1}'), m); s.activated.connect(lambda k=k: sh.select(k)); self.shortcuts.append(s)
        s = QShortcut(QKeySequence('F6'), m); s.activated.connect(self.toggle_mini); self.shortcuts.append(s)
        s = QShortcut(QKeySequence('Esc'), m); s.activated.connect(self.stop_talking); self.shortcuts.append(s)
        if m.tray and m.tray.contextMenu():
            self.tray_action = QAction('Mini window', m); self.tray_action.triggered.connect(self.toggle_mini); m.tray.contextMenu().insertAction(m.tray.contextMenu().actions()[0], self.tray_action)
        self.captions = CaptionOverlay(self.j); self.set_state('idle'); app.aboutToQuit.connect(self.voice_stop)
        if self.j['features']['voice']: QTimer.singleShot(600, self.voice_resume)
        if self.j['mini'].get('visible') and self.j['features']['mini']: QTimer.singleShot(400, self.show_mini)

    def detach(self):
        m = self.main; self.attached = False; self.speak_timer.stop(); self.voice_stop()
        if self.textbox: self.textbox.hide(); self.textbox.deleteLater(); self.textbox = None
        if self.mini: self.mini.hide(); self.mini.deleteLater(); self.mini = None
        kwin.unload_script(kwin.ABOVE_SCRIPT)
        if self.captions: self.captions.clear(); self.captions.deleteLater(); self.captions = None
        for s in self.shortcuts: s.setEnabled(False); s.deleteLater()
        self.shortcuts = []
        if self.tray_action and m.tray and m.tray.contextMenu(): m.tray.contextMenu().removeAction(self.tray_action)
        self.tray_action = None
        self.hotkeys_stop()
        if self.shell:
            self.shell.orb.timer.stop()
            for k, label, w in m.page_defs: self.shell.stack.removeWidget(w); m.tabs.addTab(w, label)
            m.takeCentralWidget(); m.setCentralWidget(m.tabs); m.tabs.show()
            for k in ('models', 'memory'):
                pass
            self.models_page.deleteLater(); self.memory_page.deleteLater(); self.shell.deleteLater(); self.shell = None
        QApplication.instance().setStyleSheet(''); self.restyle_live(theme.colors())

    # ------------------------------------------------------------------ look
    def apply_theme(self):
        app = QApplication.instance()
        spec = theme.theme_spec(self.j)
        use = bool(self.j['features']['theme']) or spec is not None
        app.setStyleSheet(theme.stylesheet(self.j['a11y']['highContrast'], spec) if use else '')
        self.restyle_live(theme.active_colors(self.j))

    def restyle_live(self, c):
        '''2.8.3: every themed piece follows the theme at once: collapsible headers, orbs, icon buttons, mini window, type box, captions.'''
        from disclose import DisclosureHeader
        theme.set_current(c); app = QApplication.instance()
        for w in app.allWidgets():
            if isinstance(w, DisclosureHeader): w.restyle(c)
            elif isinstance(w, IconButton): w.set_accent(c['accent'], c['bad'])
        for o in self.orbs(): o.set_accent(c['accent'])
        if self.mini: self.mini.high = bool(self.j['a11y'].get('highContrast')); self.mini.apply_colors(c)
        if self.textbox: self.textbox.apply_colors(c)
        if self.captions: self.captions.apply(self.j)

    def orbs(self): return [o for o in (self.shell.orb if self.shell else None, self.mini.orb if self.mini else None) if o]

    def apply_config(self, path=''):
        j = self.j
        for o in self.orbs(): o.set_style(j['orb']['style']); o.set_reduced(j['a11y']['reducedMotion'])
        if self.shell:
            self.shell.orb.set_side(j['orb']['size']); self.shell.orb.setVisible(j['features']['orb'])
        if path in ('a11y.highContrast', 'features.theme', 'themeName') or str(path).startswith('customThemes'):
            self.apply_theme()
        if path == 'mini.alwaysOnTop' and self.mini: self.mini.set_always_on_top(j['mini']['alwaysOnTop'])
        if path == 'features.mini' and not j['features']['mini'] and self.mini: self.mini.hide()
        if path == 'features.vision':
            if self.shell: self.shell.b_eye.setVisible(bool(j['features']['vision']))
            self.eyes_ctl().on_vision_toggle(bool(j['features']['vision']))
        if path == 'features.control' and self.shell: self.shell.ctl_dot.setVisible(bool(j['features']['control']))
        if path.startswith('voice.') or path in ('features.wake', 'vision.hotkey', 'vision.voicePhrase'):
            if self.voice and self.voice.running(): self.voice.configure(self.voice_cfg())
            if path in ('voice.pttHotkey', 'voice.textHotkey', 'vision.hotkey'): self.hotkeys_reload()
        if self.captions:
            self.captions.apply(j)
            if not self.captions_active(): self.captions.clear()

    # ------------------------------------------------------------------ eyes and hands (optional; imported only when used)
    def eyes_ctl(self):
        if self.eyes is None:
            from .eyes.controller import EyesController
            self.eyes = EyesController(self)
        return self.eyes

    def intercept(self, text, show_user=True):
        """Chat messages the JARVIS features answer themselves (look at my screen, download, do: ...). Anything else goes on to the model."""
        j = self.j['features']
        if not (j['vision'] or j['control'] or self.eyes):
            from .eyes import vision, control
            if not (vision.parse_request(text) or control.PREFIX.match(text)): return False
        return self.eyes_ctl().handle(text, show_user)

    def look_now(self):
        if not self.j['features']['vision']: self.main.statusBar().showMessage('Turn on Screen vision in Settings → Eyes and hands first.', 6000); return
        self.eyes_ctl().look(None, None, False, None)

    def set_eyes_busy(self, on):
        self.eyes_busy = bool(on); self._refresh_state()
        if self.shell: self.shell.eye_dot.setVisible(self.eyes_busy)

    def set_vision_feature(self, on):
        cfg.set_path(self.j, 'features.vision', bool(on)); self.apply_config('features.vision'); return True

    def activate_eyes(self):
        """Turn screen vision on. Hands stay off until the existing confirm checkbox is used."""
        already = bool(self.j['features'].get('vision'))
        self.set_vision_feature(True)
        detail = getattr(self.main, 'jv_detail', None)
        if detail is not None and hasattr(detail, 'vis_chk'):
            detail.vis_chk.blockSignals(True)
            detail.vis_chk.setChecked(True)
            detail.vis_chk.blockSignals(False)
        if already:
            self.notice('Eyes are already on. Say “look at my screen” when you want a description. Hands stay off until you turn them on in Settings.')
        else:
            self.notice('Eyes are on. Say “look at my screen” when you want a description. Hands stay off until you turn them on in Settings.')

    def set_control_feature(self, on):
        """Turning control on needs an explicit confirmation; turning it off never does."""
        if on and not self.eyes_ctl().confirm_control(): cfg.set_path(self.j, 'features.control', False); self.apply_config('features.control'); return False
        cfg.set_path(self.j, 'features.control', bool(on)); self.apply_config('features.control'); return True

    # ------------------------------------------------------------------ mini window
    def show_mini(self):
        if not self.j['features']['mini']: return
        if self.mini is None:
            self.mini = MiniWindow(self.j); self.mini.micToggled.connect(self.set_listening); self.mini.muteToggled.connect(self.set_muted)
            self.mini.settingsClicked.connect(self.open_settings); self.mini.stopClicked.connect(self.stop_talking); self.mini.quitClicked.connect(QApplication.quit); self.mini.closed.connect(self._mini_closed)
            self.mini.b_spk.setChecked(bool(self.j['voice']['muted'])); self.mini.set_state(self.state_name)
            for who, t in [(('you' if x['role'] == 'user' else 'aime'), speakable(x['text'])) for x in self.main.turns[-4:]]:
                if t: self.mini.add_line(who, t[-240:])
        g = QApplication.primaryScreen().availableGeometry(); x, y = g.right() - self.mini.width() - 24, g.bottom() - self.mini.height() - 24
        first = not self.mini.isVisible()
        self.mini.move(x, y); self.mini.show()
        if first: QTimer.singleShot(300, lambda: self.mini and kwin.place(MINI_TITLE, x, y, self.mini.width(), self.mini.height()))   # KWin maps the window after show()
        cfg.set_path(self.j, 'mini.visible', True); self.mini.orb._sync_timer()
        if first and self.j['features']['voice'] and not self.j['features']['wake'] and not getattr(self, '_wake_hint', False):
            self._wake_hint = True; self.mini.add_line('aime', f'Wake word is off, so I won\'t answer to my name. Turn on Settings → Voice → Wake word, or press {self.j["voice"]["pttHotkey"]} to talk.')

    def _mini_closed(self):
        if self.attached and self.mini and not self.mini.isVisible(): cfg.set_path(self.j, 'mini.visible', False)

    def toggle_mini(self):
        if self.mini and self.mini.isVisible(): self.mini.hide()
        else: self.show_mini()

    def open_settings(self):
        self.main.user_show(); self.shell.select('settings')       # explicit user click

    # ------------------------------------------------------------------ state
    def set_state(self, s):
        self.state_name = s
        for o in self.orbs(): o.set_state(s)
        if self.shell: self.shell.state.setText(s.upper())
        if self.mini: self.mini.set_state(s)

    def _refresh_state(self):
        talking = bool(self.speaking or self.tts)
        self.set_state('listening' if self.listening else 'speaking' if talking else 'thinking' if (self.busy or self.eyes_busy or getattr(self, 'transcribing', False)) else 'idle')
        if talking and not getattr(self, '_esc_hinted', False):
            self._esc_hinted = True
            if hasattr(self.main, 'show_talk_hint'): self.main.show_talk_hint(True)
            if hasattr(self.main, 'notify') and not getattr(self, '_talk_notified', False):
                self._talk_notified = True   # 2.0: once per run, not on every sentence
                self.main.notify('AIME is talking', 'Press Esc to stop her talking')
        elif not talking and getattr(self, '_esc_hinted', False):
            self._esc_hinted = False
            if hasattr(self.main, 'show_talk_hint'): self.main.show_talk_hint(False)

    def _stop_speaking(self): self.speaking = False; self._refresh_state()

    def set_busy(self, busy):
        if busy != self.busy: self.busy = busy; self._refresh_state()

    def set_listening(self, on):
        """Mic buttons. With the voice engine running they start/stop a real utterance; otherwise they only show the state."""
        if self.voice and self.voice.running():
            (self.voice.stop_speak(), self.voice.listen()) if on else self.voice.stop_listen()
            self._sync_mic_buttons(bool(on)); return
        self.listening = bool(on); self._sync_mic_buttons(self.listening); self._refresh_state()

    def _sync_mic_buttons(self, on):
        for b in ((self.shell.b_mic if self.shell else None), (self.mini.b_mic if self.mini else None)):
            if b and b.isChecked() != on: b.blockSignals(True); b.setChecked(on); b.blockSignals(False)

    def set_muted(self, on):
        cfg.set_path(self.j, 'voice.muted', bool(on))
        for b in ((self.shell.b_spk if self.shell else None), (self.mini.b_spk if self.mini else None)):
            if b and b.isChecked() != bool(on): b.blockSignals(True); b.setChecked(bool(on)); b.blockSignals(False)
        if on and self.voice: self.voice.stop_speak()
        if self.captions and not self.captions_active(): self.captions.clear()

    def captions_active(self):
        c = self.j['captions']; return bool(self.j['features']['captions'] and (c['enabled'] or (c['autoWhenMuted'] and self.j['voice']['muted'])))

    def captions_preview(self):
        if self.captions: self.captions.say('Hello, I am Amy. This is how my captions will look on your screen.', 5000)

    # ------------------------------------------------------------------ chat feed (called by the main window)
    def new_turn(self, voice=False): self.ai_new = True; self._sp_len = 0; self._spoke = 0; self._spoken_total = 0; self._barged = False; self.voice_turn = bool(voice)

    def feed_user(self, text, voice=False):
        self.new_turn(voice)
        if self.voice: self.voice.stop_speak()
        if self.mini: self.mini.add_line('you', text[:240])

    def feed_ai(self, full_text):
        sp = speakable(full_text)
        if len(sp) > self._sp_len:                       # real prose (not a status line) is arriving: AIME is "speaking"
            self._sp_len = len(sp); self.speaking = True; self._refresh_state(); self.speak_timer.start(1400)
            if self.mini: self.mini.add_line('aime', sp[-260:], replace_last=not self.ai_new); self.ai_new = False
            if self.captions and self.captions_active(): self.captions.say(sp[-200:])

    def end_turn(self):
        """Speech output: only for a turn that started by voice, only its final reply, and only a short spoken summary of it
        (never history, banners, code, tool output or logs; the full text stays on screen)."""
        if not getattr(self, 'voice_turn', False): return
        self.voice_turn = False
        last = getattr(self, '_last_text', '') or ''
        if '⚠️ connection problem' in last: self.notice('I could not reach the AIME service: ' + last.split('connection problem:', 1)[-1].strip()[:120])
        elif not last.strip(): self.notice('No reply came back from the model. Try again, or check the Models tab.')
        if not (self.voice and self.voice.running()) or self.j['voice']['muted'] or self._barged: return
        say = spoken_summary(last)
        if say: self.last_spoken = say; self.voice.speak(say)

    # ------------------------------------------------------------------ hard stop
    def stop_talking(self):
        """Esc, the stop buttons, the talk hotkey while she talks, or saying "stop": silence AIME at once (kills the audio player)."""
        self._barged = True; self.voice_turn = False
        if self.voice: self.voice.stop_speak()
        self.tts = False; self.speaking = False; self._refresh_state()

    # ------------------------------------------------------------------ voice engine lifecycle
    def voice_cfg(self):
        v = self.j['voice']; f = self.j['features']
        return dict(voice=v['voice'], speed=v['speed'], volume=v['volume'], bargeIn=v['bargeIn'], wake=bool(f['wake']), wakeEngine=v['wakeEngine'], wakeSpelling=v['wakeSpelling'],
                    wakeThreshold=v['wakeThreshold'], micDevice=v['micDevice'], micGain=v.get('micGain', 'auto'), sttModel=v['sttModel'] if v['sttModel'] in vdeps.installed_stt() else (vdeps.installed_stt() or ['base.en'])[0])

    def set_voice_feature(self, on):
        """Settings toggle. Turning voice on the first time asks before downloading anything."""
        if on and not self.ensure_voice():
            cfg.set_path(self.j, 'features.voice', False); return False
        cfg.set_path(self.j, 'features.voice', bool(on))
        if on: self.voice_start()
        else:
            cfg.set_path(self.j, 'features.wake', False); self.voice_stop()
        return True

    def ensure_voice(self, voice=None):
        steps = vdeps.plan(stt=['tiny.en', self.j['voice']['sttModel']] if self.j['features']['wake'] else [self.j['voice']['sttModel']], voice=voice or (self.j['voice']['voice'] or None))
        if not steps: return True
        from .voice.ui import InstallDialog
        dlg = InstallDialog(self.main, steps); dlg.exec()
        return dlg.ok and not vdeps.plan(stt=[self.j['voice']['sttModel']], voice=voice or (self.j['voice']['voice'] or None))

    def voice_resume(self):
        """On start-up with voice already enabled: only start if everything is installed (never downloads without asking)."""
        if self.attached and self.j['features']['voice'] and not vdeps.plan(stt=[self.j['voice']['sttModel']], voice=self.j['voice']['voice'] or None): self.voice_start()
        elif self.attached and self.j['features']['voice']: self.main.statusBar().showMessage('Voice is on but its components are missing: open Settings → Voice to install them', 12000)

    def voice_start(self):
        if self.voice and self.voice.running(): self.voice.configure(self.voice_cfg()); self.ensure_hotkeys(); return
        from .voice.client import VoiceClient
        c = self.voice = VoiceClient(self)
        c.transcript.connect(self.on_transcript); c.state.connect(self.on_vstate); c.mic.connect(self.set_mic_live); c.speaking.connect(self.on_tts)
        c.wake.connect(self.on_wake); c.barge.connect(self.on_barge); c.error.connect(lambda m: self.notice('Voice problem: ' + m)); c.empty.connect(self.on_empty)
        c.start(self.voice_cfg())
        self.ensure_hotkeys()

    def voice_stop(self):
        if self.voice: self.voice.stop(); self.voice.deleteLater(); self.voice = None
        self.listening = False; self.tts = False; self.set_mic_live(False); self._sync_mic_buttons(False)
        if self.attached: self._refresh_state()

    def hotkeys_stop(self):
        if self.hotkeys: self.hotkeys.stop(); self.hotkeys.deleteLater(); self.hotkeys = None
        short = getattr(self, '_eyes_shortcut', None)
        if short:
            short.setEnabled(False); short.deleteLater(); self._eyes_shortcut = None

    def ensure_hotkeys(self):
        if not self.hotkeys:
            from .hotkeys import Hotkeys
            from .textbox import TextBox
            self.hotkeys = Hotkeys(self)
            self.hotkeys.talk.connect(self.talk_toggle)
            self.hotkeys.textbox.connect(self.show_textbox)
            self.hotkeys.eyes.connect(self.activate_eyes)
            if not self.textbox:
                self.textbox = TextBox()
                self.textbox.submitted.connect(lambda t: self.main.send(t, True))
        self.hotkeys_reload()

    def hotkeys_reload(self):
        v = self.j['voice']
        if not self.hotkeys: return
        from .eyes_activate import accept_eyes_hotkey, DEFAULT_HOTKEY
        from .voice.client import log_event
        raw = (self.j.get('vision') or {}).get('hotkey') or DEFAULT_HOTKEY
        eyes = accept_eyes_hotkey(raw, v.get('pttHotkey'))
        if raw and not eyes:
            self.notice('Eyes hotkey was not set: it clashes with the talk key (Meta+Space). Pick another letter.')
        self._bind_local_eyes(eyes)
        ok = self.hotkeys.start(v['pttHotkey'], v['textHotkey'], eyes)
        for c in getattr(self.hotkeys, 'conflicts', []): self.notice(f'Hotkey not set: {c}. Pick another key in Settings → Voice.')
        if ok:
            log_event('hotkey', f'registered talk={v["pttHotkey"]} type={v["textHotkey"]} eyes={eyes or "-"}')
        else:
            why = getattr(self.hotkeys, 'error', '') or 'KWin did not load the shortcut scripts'
            log_event('hotkey', why)
            if self.j['features'].get('voice'):
                self.notice('Talk key was not registered. ' + why)

    def _bind_local_eyes(self, seq):
        old = getattr(self, '_eyes_shortcut', None)
        if old:
            old.setEnabled(False); old.deleteLater(); self._eyes_shortcut = None
        if not seq:
            return
        self._eyes_shortcut = QShortcut(QKeySequence(seq), self.main)
        self._eyes_shortcut.activated.connect(self.activate_eyes)

    # ---- events from the worker
    def on_transcript(self, text, source):
        if STOP_WORDS.match(text or ''):                                          # "stop" / "Amy, stop": just be quiet, never sent as a chat command
            self.stop_talking()
            if self.mini: self.mini.add_line('you', f'“{text.strip()}” (stopped)')
            return
        if text.strip():
            if self.models_online() is False: self.offer_model_setup(speak=False)
            self.main.send(text.strip(), True, voice=True)
        else: self.on_empty('no-speech')

    def on_vstate(self, v):
        self.listening = (v == 'listening'); self.transcribing = (v == 'thinking'); self._sync_mic_buttons(self.listening); self._refresh_state()

    def notice(self, msg):
        """Something the user must see even with the main window minimized: mini window line + captions + status bar."""
        if self.mini: self.mini.add_line('aime', msg)
        if self.captions and self.captions_active(): self.captions.say(msg, 6000)
        self.main.statusBar().showMessage(msg, 10000)

    def models_online(self):
        """True if any model is listed, False if the list is empty, None if the local service did not answer."""
        import json as _json, urllib.request
        from localapi import auth_headers
        url = os.environ.get('AIME_URL', 'http://127.0.0.1:8765').rstrip('/') + '/api/models'
        try:
            req = urllib.request.Request(url, headers=auth_headers())
            with urllib.request.urlopen(req, timeout=3) as r:
                data = _json.loads(r.read() or b'[]')
            return bool(data) if isinstance(data, list) else None
        except Exception:
            return None

    def offer_model_setup(self, speak=True):
        """Heard speech, but nothing can answer it. Show that, and offer Ollama once. This Flatpak does not contain a model.
        speak=False when the chat reply will say the same sentence out loud."""
        from PyQt6.QtWidgets import QMessageBox
        from .voice.client import log_event
        say = 'I heard you, but no model is running. Ollama is not installed, and this app does not include one.'
        log_event('model', 'none')
        self.notice(say)
        if speak and self.voice and self.voice.running() and not self.j['voice']['muted']:
            self.voice.stop_speak(); self.voice.speak(say)
        if getattr(self, '_offered_model', False): return
        self._offered_model = True
        box = QMessageBox(self.main)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle('AIME needs a model')
        box.setText('No language model is running. This Flatpak does not include one. Installing Ollama asks for your password once, and the model stays on this machine.')
        yes = box.addButton('Install Ollama', QMessageBox.ButtonRole.AcceptRole)
        box.addButton('Not now', QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is yes: self.main.check_deps()

    def on_empty(self, reason):
        self.notice({'too-short': "That was too short for me to hear. Press the talk key, speak, then pause.",
                     'stt-error': "Speech recognition failed (see Settings → Voice).",
                     'filtered': "I only heard noise. Try again a little closer to the microphone."}.get(reason, "I didn't catch that. Try again a little closer to the microphone."))

    def on_tts(self, on): self.tts = bool(on); self._refresh_state()

    def on_wake(self, text):
        if self.mini: self.mini.add_line('you', '“Amy”')

    def on_barge(self):
        self._barged = True
        if self.mini: self.mini.add_line('you', '(interrupted)')

    def set_mic_live(self, on):
        self.mic_live = bool(on)
        if self.shell: self.shell.mic_dot.setVisible(self.mic_live)
        if self.mini: self.mini.set_mic_live(self.mic_live)

    def talk_toggle(self):
        if not (self.voice and self.voice.running()): self.notice('Voice is off: turn it on in Settings → Voice.'); return
        if self.tts: self.stop_talking()                                  # hotkey while she talks = stop (press again to talk)
        elif self.listening: self.voice.stop_listen()
        else: self.voice.stop_speak(); self.voice.listen()

    def show_textbox(self):
        if self.textbox: self.textbox.popup()

    def test_voice(self):
        if self.voice and self.voice.running(): self.voice.stop_speak(); self.voice.speak('Hi, this is my voice.', play_only=True)   # 2.8.0: play only, never listens
        else: self.main.statusBar().showMessage('Turn Voice on first', 4000)
