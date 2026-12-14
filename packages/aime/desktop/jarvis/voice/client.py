"""GUI-side handle for the voice worker process (QProcess, JSON lines)."""
import json, os, time
from PyQt6.QtCore import QObject, QProcess, QProcessEnvironment, pyqtSignal
from . import deps

WORKER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'worker.py')


LOG = os.path.join(deps.DATA, 'voice.log')


def log_event(kind, text):
    _log(kind, text)


def _log(kind, text):
    """Local-only troubleshooting log: wake detections and voice errors (no full transcripts). Kept small."""
    try:
        if os.path.exists(LOG) and os.path.getsize(LOG) > 200_000: os.replace(LOG, LOG + '.1')
        fd = os.open(LOG, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        zone = time.strftime('%Z') or time.strftime('%z') or 'local'
        with os.fdopen(fd, 'a') as f: f.write(f'{time.strftime("%Y-%m-%d %H:%M:%S")} {zone} {kind}: {text[:120]}\n')
    except OSError: pass


class VoiceClient(QObject):
    transcript = pyqtSignal(str, str); state = pyqtSignal(str); mic = pyqtSignal(bool); speaking = pyqtSignal(bool); wake = pyqtSignal(str)
    barge = pyqtSignal(); empty = pyqtSignal(str); error = pyqtSignal(str); ready = pyqtSignal(); stopped = pyqtSignal(); speak_done = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent); self.proc = None; self.buf = b''; self.cfg = {}

    def running(self): return self.proc is not None and self.proc.state() != QProcess.ProcessState.NotRunning

    def start(self, cfg):
        if self.running(): self.configure(cfg); return True
        if not os.path.exists(deps.PY): return False
        self.proc = QProcess(self); env = QProcessEnvironment.systemEnvironment(); env.insert('AIME_VOICE_DIR', deps.DATA); env.insert('PYTHONUNBUFFERED', '1'); self.proc.setProcessEnvironment(env)
        self.proc.readyReadStandardOutput.connect(self._read); self.proc.readyReadStandardError.connect(lambda: self.proc.readAllStandardError())
        self.proc.finished.connect(lambda *_: self.stopped.emit()); self.cfg = cfg
        self.proc.start(deps.PY, [WORKER]); return True

    def configure(self, cfg): self.cfg = cfg; self._send(cmd='config', cfg=cfg)

    def _send(self, **c):
        if self.running(): self.proc.write((json.dumps(c) + '\n').encode())

    def listen(self): self._send(cmd='listen')
    def stop_listen(self): self._send(cmd='stop_listen')
    def speak(self, text, uid=None, play_only=False): self._send(cmd='speak', text=text, id=uid, playOnly=bool(play_only))
    def stop_speak(self): self._send(cmd='stop_speak')

    def stop(self):
        if self.running():
            self._send(cmd='quit'); self.proc.waitForFinished(1500)
            if self.running(): self.proc.kill(); self.proc.waitForFinished(1000)
        self.proc = None

    def _read(self):
        self.buf += bytes(self.proc.readAllStandardOutput())
        while b'\n' in self.buf:
            line, self.buf = self.buf.split(b'\n', 1)
            try: e = json.loads(line)
            except Exception: continue
            k = e.get('ev')
            if k in ('wake', 'error', 'ready'): _log(k, e.get('text') or e.get('msg') or '')
            if k == 'ready': self.configure(self.cfg); self.ready.emit()
            elif k == 'transcript':
                t = e.get('text', '')
                _log('heard', (f'{len(t.split())} words' if t else f'nothing usable ({e.get("reason") or "empty"}; whisper said {e.get("raw", "")!r})') +
                     f' after {e.get("secs", "?")} s, speech detected={e.get("detected")}, noise floor={e.get("floor")}, via {e.get("source", "")}')
                if t: self.transcript.emit(t, e.get('source', ''))
                else: self.empty.emit(e.get('reason') or 'no-speech')
            elif k == 'state':
                if e.get('v') == 'listening': _log('listen', e.get('source') or 'ptt')
                self.state.emit(e.get('v', ''))
            elif k == 'mic':
                if e.get('on'): _log('mic', e.get('via') or 'open')
                self.mic.emit(bool(e.get('on')))
            elif k == 'speaking': self.speaking.emit(bool(e.get('on')))
            elif k == 'wake': self.wake.emit(e.get('text', ''))
            elif k == 'barge_in': self.barge.emit()
            elif k == 'speak_done': self.speak_done.emit()
            elif k == 'error': self.error.emit(e.get('msg', ''))
