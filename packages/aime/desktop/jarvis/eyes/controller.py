"""Glue between the chat/UI and the Eyes and Hands modules. Created only when Vision or Control is switched on (or asked for)."""
import re, threading
from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtWidgets import QDialog
from . import capture, control, vision, ui
from .. import cfg


class EyesController(QObject):
    captured = pyqtSignal(object, str, str, str)            # turn, path, mode, question
    done = pyqtSignal(object, str, bool)                    # turn, text, final
    pulled = pyqtSignal(str)                                # model name
    busy = pyqtSignal(bool)

    def __init__(self, rt):
        super().__init__(rt); self.rt = rt; self.main = rt.main; self.pending = None; self.gate = control.Gate(lambda: bool(self.rt.j['features']['control']), self.ask)
        self.captured.connect(self._on_captured); self.done.connect(self._on_done); self.pulled.connect(self._on_pulled); self.busy.connect(rt.set_eyes_busy); self.vision_gen = 0

    def vision_on(self):
        return bool(self.rt.j['features'].get('vision'))

    # ---------------------------------------------------------------- chat entry
    def handle(self, text, show_user=True):
        t = text.strip(); j = self.rt.j; low = t.lower()
        if self.pending:
            m = re.match(r'^(?:ok,?\s*|yes,?\s*)?download(?:\s+(\S+?))?[.!]?$', low)
            if m: self.start_pull(text, show_user, m.group(1)); return True
            if re.match(r'^(skip|cancel|no|not now|no thanks)[.!]?$', low): self.pending = None; self.say(text, show_user, 'Okay, nothing will be downloaded. Screen vision stays unavailable until a vision model is installed.'); return True
            self.pending = None
        from ..eyes_activate import is_eyes_phrase, DEFAULT_PHRASE
        phrase = (j.get('vision') or {}).get('voicePhrase') or DEFAULT_PHRASE
        if is_eyes_phrase(t, phrase):
            self.rt.activate_eyes()
            self.say(text, show_user, 'Eyes are on. Ask me to look at your screen when you want a description. Hands stay off until you turn them on in Settings.')
            return True
        if control.PREFIX.match(t):
            if not j['features']['control']: self.say(text, show_user, 'Mouse and keyboard control is off. Turn it on in Settings → Eyes and hands first.'); return True
            a = control.parse(t); turn = self.main.local_turn(text, show_user)
            if isinstance(a, tuple): self.main.local_update(turn, a[1], True); return True
            ok, msg = self.gate.request(a); self.main.local_update(turn, msg, True); return True
        req = vision.parse_request(t)
        if req:
            if not j['features']['vision']: self.say(text, show_user, 'Screen vision is off. Turn it on in Settings → Eyes and hands, then ask me again.'); return True
            self.look(req[0], req[1], show_user, text); return True
        return False

    def say(self, user_text, show_user, reply):
        turn = self.main.local_turn(user_text, show_user); self.main.local_update(turn, reply, True); return turn

    # ---------------------------------------------------------------- vision
    def look(self, question=None, mode=None, show_user=True, user_text=None):
        vc = self.rt.j['vision']
        turn = self.main.local_turn(user_text or 'Look at my screen.', show_user and user_text is not None)
        try: base = vision.base_url(vc)
        except Exception as e: self.main.local_update(turn, f'👁 {e}', True); return
        self.main.local_update(turn, '👁 Checking the vision model…'); self.busy.emit(True)
        def work():
            try:
                if not self.vision_on(): self.done.emit(turn, '👁 Screen vision is off. Nothing was captured.', True); self.busy.emit(False); return
                pl = vision.plan(vc, base)
                if not pl['model']:
                    if pl.get('suggest'): self.pending = {'suggest': [c['model'] for c in pl['suggest'] if c['fits']]}
                    self.done.emit(turn, '\n\n'.join(pl['lines']), True); self.busy.emit(False); return
                if not self.vision_on(): self.done.emit(turn, '👁 Screen vision is off. Nothing was captured.', True); self.busy.emit(False); return
                self.done.emit(turn, '👁 Looking at your screen…', False)
                active = (mode == 'active') or vc['region'] == 'active'
                path = capture.grab(active)
                if not self.vision_on():
                    capture.wipe(path); self.done.emit(turn, '👁 Screen vision was turned off. Nothing was sent.', True); self.busy.emit(False); return
                self.captured.emit(turn, path, mode or '', (question or '') + '\x00' + pl['model'])
            except Exception as e: self.done.emit(turn, f'👁 I could not look at the screen: {e}', True); self.busy.emit(False)
        threading.Thread(target=work, daemon=True).start()

    def _on_captured(self, turn, path, mode, qm):
        if not self.vision_on():
            capture.wipe(path); self.done.emit(turn, '👁 Screen vision was turned off. Nothing was sent.', True); self.busy.emit(False); return
        question, model = qm.split('\x00', 1); vc = self.rt.j['vision']
        try: base = vision.base_url(vc)
        except Exception as e:
            capture.wipe(path); self.done.emit(turn, f'👁 {e}', True); self.busy.emit(False); return
        try:
            region = None
            if mode == 'ask' or vc['region'] == 'ask':
                self.main.local_update(turn, '👁 Drag over the part of the screen you want me to look at (Esc cancels).')
                picker = ui.RegionPicker(path); region = picker.pick()
                if not region: capture.wipe(path); self.done.emit(turn, '👁 Cancelled: nothing was captured or sent anywhere.', True); self.busy.emit(False); return
            else: region = capture.parse_region(vc['region'])
            capture.prepare(path, region)
        except Exception as e: capture.wipe(path); self.done.emit(turn, f'👁 I could not use the screenshot: {e}', True); self.busy.emit(False); return
        def work():
            try:
                if not self.vision_on():
                    self.done.emit(turn, '👁 Screen vision was turned off. Nothing was sent.', True); return
                ans = vision.describe(vc, base, model, path, question or None)
                self.done.emit(turn, f'👁 Looked at your screen ({model}, on this computer).\n\n{ans}' + (f'\n\n_Screenshot kept at `{path}`._' if vc['keep'] else ''), True)
            except Exception as e: self.done.emit(turn, f'👁 I could not describe the screen: {e}', True)
            finally:
                if not vc['keep']: capture.wipe(path)
                self.busy.emit(False)
        threading.Thread(target=work, daemon=True).start()

    def _on_done(self, turn, text, final): self.main.local_update(turn, text, final)

    def start_pull(self, user_text, show_user, name=None):
        if not self.vision_on():
            self.pending = None
            self.say(user_text, show_user, 'Screen vision is off. Nothing will be downloaded.')
            return
        vc = self.rt.j['vision']; cands = (self.pending or {}).get('suggest') or []
        try: base = vision.base_url(vc)
        except Exception as e:
            self.pending = None
            self.say(user_text, show_user, str(e))
            return
        model = next((c for c in cands if name and (c == name or c.startswith(name))), cands[0] if cands else None); self.pending = None
        turn = self.main.local_turn(user_text, show_user)
        if not model: self.main.local_update(turn, 'There is nothing to download that fits in free memory right now.', True); return
        self.main.local_update(turn, f'⬇ Downloading **{model}** (you said download)…'); self.busy.emit(True)
        def work():
            try:
                vision.pull(base, model, lambda pct, st: self.done.emit(turn, f'⬇ Downloading **{model}**… {st}' + (f' {pct}%' if pct is not None else ''), False))
                self.pulled.emit(model); self.done.emit(turn, f'✅ **{model}** is installed. Ask me to look at your screen any time.', True)
            except Exception as e: self.done.emit(turn, f'⚠️ The download failed: {e}', True)
            finally: self.busy.emit(False)
        threading.Thread(target=work, daemon=True).start()

    def _on_pulled(self, model): cfg.set_path(self.rt.j, 'vision.model', model)

    def on_vision_toggle(self, on):
        """Turning vision on checks the plan and, if no vision model is installed, posts the suggestions in the chat. It never downloads."""
        self.vision_gen += 1
        if not on: self.pending = None; return
        self.look_plan()

    def look_plan(self):
        vc = self.rt.j['vision']; turn = self.main.local_turn('', False)
        try: base = vision.base_url(vc)
        except Exception as e: self.main.local_update(turn, f'👁 {e}', True); return
        self.main.local_update(turn, '👁 Checking for a vision model…')
        def work():
            pl = vision.plan(vc, base)
            if pl.get('suggest') and not pl['model']: self.pending = {'suggest': [c['model'] for c in pl['suggest'] if c['fits']]}
            self.done.emit(turn, '\n\n'.join(pl['lines']), True)
        threading.Thread(target=work, daemon=True).start()

    # ---------------------------------------------------------------- control
    def ask(self, a, text, backend, note):
        d = ui.ApprovalDialog(self.main, text, backend, note); d.exec(); return bool(d.approved)

    def confirm_control(self):
        b, note = control.backend(); return ui.ConfirmControl(self.main, b, note).exec() == QDialog.DialogCode.Accepted
