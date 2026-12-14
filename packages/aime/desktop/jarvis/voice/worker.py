#!/usr/bin/env python3
"""AIME voice worker (runs inside the private voice venv, as the user, never root).

stdin  : JSON lines  {"cmd": ...}
stdout : JSON lines  {"ev": ...}   (stdout is re-pointed so library chatter can't corrupt the protocol)

 STT  : whisper.cpp (pywhispercpp)   tiny.en / base.en
 TTS  : Piper                         pronounces AIME as "Amy"
 VAD  : Silero (via openWakeWord's bundled onnx)
 wake : default = keyword spotting with whisper-tiny on VAD-gated segments ("AIME"/"Amy"); optional openWakeWord model (Hey Jarvis)
 mic  : parecord/pw-record child process, opened only while listening, while wake word is on, or while speaking with barge-in on.
"""
import ctypes, json, os, queue, re, shutil, signal, subprocess, sys, threading, time, wave
import numpy as np

IPC = os.fdopen(os.dup(1), 'w', buffering=1); os.dup2(2, 1)
SR = 16000; FRAME = 480                                 # 30 ms @ 16 kHz
DATA = os.environ.get('AIME_VOICE_DIR') or os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share'), 'aime')
WHISPER_DIR = os.path.join(DATA, 'voice', 'whisper')

def _has_onnx(folder):
    try:
        return any(name.endswith('.onnx') for name in os.listdir(folder))
    except OSError:
        return False


def _voices():
    """A moved Local AI folder wins when it actually holds Piper voices. Otherwise use the app data dir."""
    fallback = os.path.join(DATA, 'voices')
    try:
        from local_ai.storage import source_map
        chosen = source_map().get('voices') or ''
        if chosen and _has_onnx(chosen):
            return chosen
    except Exception:
        pass
    return fallback
WAKE_RE = re.compile(r"^(?:ame|amy|aimee|aime|amie|ami|amee|emmy|emi|amey|aimy|ame|ayme|amay)$")
HALLU = re.compile(r'^\W*(?:\[.*?\]|\(.*?\)|you|thank you\.?|thanks for watching\.?|bye\.?)?\W*$', re.I)


def _die_with_parent(sig=signal.SIGKILL):
    """Linux: the kernel sends us `sig` when our parent dies, so no audio child can outlive AIME."""
    try: ctypes.CDLL('libc.so.6', use_errno=True).prctl(1, int(sig), 0, 0, 0)          # PR_SET_PDEATHSIG
    except Exception: pass


def child(cmd, **kw):
    """Audio helper (paplay/parecord) in its own process group, killed if this worker dies."""
    return subprocess.Popen(cmd, preexec_fn=_die_with_parent, start_new_session=True, **kw)


def kill_child(p):
    """TERM first (Flatpak's flatpak-spawn forwards it to the host player), then KILL whatever is left of the group."""
    if not p: return
    for sg, wait in ((signal.SIGTERM, 0.25), (signal.SIGKILL, 1.0)):
        try: os.killpg(p.pid, sg)
        except Exception:
            try: p.send_signal(sg)
            except Exception: pass
        try: p.wait(timeout=wait); return
        except Exception: pass


def emit(**kw):
    try: IPC.write(json.dumps(kw) + '\n')
    except Exception: pass


DEBUG = bool(os.environ.get('AIME_VOICE_DEBUG'))
def dbg(**kw):
    if DEBUG: emit(ev='dbg', **kw)


def wake_match(text, spelling=None):
    """(index of the name among the first words, the rest of the utterance) or (None, ''). Accepts what whisper writes for "Amy":
    Amy, Aimee, Amie, AIME, A.I.M.E., A-I-M-E, A I M E, Amy's, with up to two words before it ("Hello Amy, you there?", "Hey, Amy")."""
    t = re.sub(r"\b([A-Za-z])[.\-\s]+(?=[A-Za-z]\b)", r"\1", text or '')     # spelled-out letters: A.I.M.E / A-I-M-E / A I M E -> AIME
    toks = t.split(); phrase = (spelling or 'amy').lower()
    for i, tok in enumerate(toks[:3]):
        w = re.sub(r"['\u2019]s$", '', re.sub(r"[^a-z'\u2019]", '', tok.lower()))
        if w and (WAKE_RE.match(w) or w == phrase):
            return i, ' '.join(toks[i + 1:]).strip(' ,.!?')
    return None, ''


def _words(s): return re.findall(r"[a-z']+", str(s or '').lower())


def is_echo(heard, recent, window=30.0):
    """2.8.0: True when what the mic heard is mostly words AIME itself said in the last 30 s."""
    h = _words(heard)
    if not h: return False
    now = time.time()
    for t, said in recent or []:
        if now - t > window: continue
        s = set(_words(said))
        if s and sum(1 for w in h if w in s) / len(h) >= 0.6: return True
    return False


def pron(t): return re.sub(r'\bAIME\b', 'Amy', t, flags=re.I)


def mic_gain_for(floor, setting='auto'):
    """Multiplier for one mic frame. 'auto' turns a slammed input down until the room sits near a normal level.
    A floor around 24000 (int16 RMS) can never clear a 'twice the floor' speech test, and Silero misses it too."""
    if setting in (None, '', 'auto'):
        if floor >= 4000: return max(0.05, min(1.0, 800.0 / float(floor)))
        return 1.0
    try: g = float(setting)
    except (TypeError, ValueError): return 1.0
    return max(0.05, min(8.0, g))


def _is_shim(path):
    try: real = os.path.realpath(path)
    except OSError: return False
    base = os.path.basename(real)
    return base in ('host-tool', 'host-tool.sh') or real.endswith('/libexec/aime/host-tool')


def recorder_bin():
    """Prefer a recorder that runs inside the sandbox and therefore uses the Flatpak pulseaudio socket.
    /app/bin/parecord is a host shim; skip it while a real binary exists."""
    names = ('parecord', 'pw-record')
    found = []
    for name in names:
        for cand in (f'/usr/bin/{name}', f'/app/bin/{name}'):
            if os.path.isfile(cand) and os.access(cand, os.X_OK): found.append(cand)
        w = shutil.which(name)
        if w: found.append(w)
    if os.environ.get('AIME_FLATPAK') == '1':
        for cand in found:
            if not _is_shim(cand): return cand
    for cand in found:
        if not _is_shim(cand): return cand
    return found[0] if found else None


class Mic:
    """Mic as 16 kHz mono int16 frames. Real device through parecord; tests can inject audio instead."""
    def __init__(self): self.p = None; self.q = queue.Queue(); self.th = None; self.on = False; self.inject = queue.Queue(); self.rt_test = os.environ.get('AIME_VOICE_TEST') == '1'

    def start(self, device='default'):
        if self.on: return
        self.on = True; self.q = queue.Queue()
        if self.rt_test: self.th = threading.Thread(target=self._fake, daemon=True)
        else:
            bin = recorder_bin()
            if not bin: emit(ev='error', msg='no microphone recorder (parecord or pw-record) on PATH'); self.on = False; return
            if os.path.basename(bin) == 'parecord' or bin.endswith('/parecord'):
                cmd = [bin, '--raw', '--format=s16le', f'--rate={SR}', '--channels=1', '--latency-msec=30', '--property=filter.want=echo-cancel']   # 2.8.0: ask PipeWire/Pulse for echo cancelling
                if device and device != 'default': cmd.append(f'--device={device}')
            else:
                cmd = [bin, '--rate', str(SR), '--channels', '1', '--format', 's16', '-P', '{ filter.want = echo-cancel }', '-']
            self.via = bin
            self.p = child(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL); self.th = threading.Thread(target=self._read, daemon=True)
        self.th.start()

    def _read(self):
        n = FRAME * 2; out = self.p.stdout
        while self.on:
            b = out.read(n)
            if not b or len(b) < n:
                if self.on: emit(ev='error', msg=f'microphone recorder exited ({getattr(self, "via", "")})')
                break
            self.q.put(np.frombuffer(b, np.int16).copy())

    def _fake(self):                                    # test mode: silence, plus anything injected, in real time
        while self.on:
            try: fr = self.inject.get_nowait()
            except queue.Empty: fr = (np.random.randn(FRAME) * 8).astype(np.int16)
            self.q.put(fr); time.sleep(FRAME / SR)

    def feed(self, wav_path):
        w = wave.open(wav_path); sr = w.getframerate(); a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32)
        if sr != SR: a = np.interp(np.arange(0, len(a), sr / SR), np.arange(len(a)), a)
        a = a.astype(np.int16)
        for i in range(0, len(a) - FRAME + 1, FRAME): self.inject.put(a[i:i + FRAME])

    def stop(self):
        self.on = False
        if self.p:
            try: self.p.terminate(); self.p.wait(1)
            except Exception: self.p.kill()
            self.p = None

    def get(self, timeout=0.2):
        try: return self.q.get(timeout=timeout)
        except queue.Empty: return None


class Speaker:
    """Piper TTS -> paplay. stop() is instant (kills the player)."""
    def __init__(self, worker): self.w = worker; self.q = queue.Queue(); self.cancel = threading.Event(); self.voice = None; self.player = None; self.out_rms = 0.0; self.env = []; self.t0 = 0.0; self.playing = False; self.t = threading.Thread(target=self.loop, daemon=True); self.t.start(); self.lock = threading.Lock(); self.last_end = 0.0

    def load(self):
        name = self.w.cfg.get('voice') or ''
        path = os.path.join(_voices(), name + '.onnx') if name else ''
        if not path or not os.path.exists(path):
            folder = _voices()
            cands = sorted(f for f in os.listdir(folder) if f.endswith('.onnx')) if os.path.isdir(folder) else []
            if not cands: raise RuntimeError('no Piper voice installed')
            path = os.path.join(folder, cands[0])
        if self.voice is None or getattr(self, 'path', '') != path:
            from piper import PiperVoice
            self.voice = PiperVoice.load(path); self.path = path
        return self.voice

    def say(self, text, uid=None):
        self.q.put((text, uid)); self.recent = [(t, s) for t, s in getattr(self, 'recent', []) if time.time() - t < 60] + [(time.time(), text)]

    def stop(self):
        self.cancel.set()
        try:
            while True: self.q.get_nowait()
        except queue.Empty: pass
        kill_child(self.player)

    def busy(self): return self.playing or not self.q.empty()

    def env_at(self, t):
        # loudness we expect to be playing at wall time t (max over +-60 ms, since latency jitters)
        if not self.t0: return 0.0
        i = int((t - self.t0) / 0.03); e = self.env[max(0, i - 2):i + 3]
        return max(e) if e and i >= 0 else 0.0

    def loop(self):
        while True:
            text, uid = self.q.get()
            self.cancel.clear()
            try: self.speak(text, uid)
            except Exception as e: emit(ev='error', msg=f'speech failed: {e}')
            finally:
                self.playing = False; self.last_end = time.time()
                if self.q.empty(): emit(ev='speak_done', id=uid); emit(ev='speaking', on=False)

    def speak(self, text, uid):
        v = self.load(); from piper import SynthesisConfig
        speed = float(self.w.cfg.get('speed', 1.0)) or 1.0; vol = max(0.0, min(1.0, float(self.w.cfg.get('volume', 0.8))))
        sc = SynthesisConfig(length_scale=1.0 / speed); sr = v.config.sample_rate
        null = os.environ.get('AIME_VOICE_NULL_PLAY') == '1'
        if not null:
            if self.cancel.is_set(): return
            self.player = child(['paplay', '--raw', '--format=s16le', f'--rate={sr}', '--channels=1'], stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.playing = True; emit(ev='speaking', on=True); saved = []; self.env = []; self.t0 = 0.0; fl = max(1, int(sr * 0.03))
        for chunk in v.synthesize(pron(text), syn_config=sc):
            if self.cancel.is_set(): break
            a = np.frombuffer(chunk.audio_int16_bytes, np.int16)
            pcm = (a.astype(np.float32) * vol).astype(np.int16); self.out_rms = float(np.sqrt(np.mean(pcm.astype(np.float32) ** 2)) + 1e-6)
            if not self.t0: self.t0 = time.time()
            pf = pcm.astype(np.float32); self.env += [float(np.sqrt(np.mean(pf[i:i + fl] ** 2))) for i in range(0, len(pf) - fl + 1, fl)]   # what is audible, per 30 ms, from the moment playback began
            if os.environ.get('AIME_VOICE_SAVE_TTS'): saved.append(pcm)
            if null:
                dur = len(pcm) / sr; t0 = time.time()
                while time.time() - t0 < dur and not self.cancel.is_set(): time.sleep(0.02)
            else:
                try: self.player.stdin.write(pcm.tobytes()); self.player.stdin.flush()
                except Exception: break
        if not null and self.player:
            try:
                if not self.cancel.is_set(): self.player.stdin.close(); self.player.wait(timeout=60)
            except Exception: pass
            self.player = None
        if saved and os.environ.get('AIME_VOICE_SAVE_TTS'):
            with wave.open(os.environ['AIME_VOICE_SAVE_TTS'], 'wb') as wf: wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr); wf.writeframes(np.concatenate(saved).tobytes())
        self.out_rms = 0.0


class Worker:
    def __init__(self):
        self.cfg = {}; self.mic = Mic(); self.speaker = Speaker(self); self.vad = None; self.stt = {}; self.oww = None
        self.mode = 'idle'; self.cmds = queue.Queue(); self.want_listen = False; self.stop_listen = False
        self.pre = []; self.seg = []; self.speech = False; self.silence = 0; self.t_listen = 0; self.wake_cool = 0; self.heard = 0; self.floor = 0.0; self.raw_floor = 0.0; self.applied_gain = 1.0
        self.echo_c = None; self.echo_lag = 0.0; self.calib = []; self.barge = 0; self.bt0 = 0.0; self.bk = 0

    # ---------------------------------------------------------------- models
    def get_vad(self):
        if self.vad is None:
            from openwakeword.vad import VAD
            self.vad = VAD()
        return self.vad

    def get_stt(self, name):
        if name not in self.stt:
            from pywhispercpp.model import Model
            p = os.path.join(WHISPER_DIR, f'ggml-{name}.bin')
            if not os.path.exists(p): raise RuntimeError(f'whisper model {name} not installed')
            self.stt[name] = Model(p, print_progress=False, print_realtime=False, n_threads=max(2, min(4, (os.cpu_count() or 4) // 2)))
        return self.stt[name]

    def transcribe(self, audio_i16, name, prompt=None):
        a = audio_i16.astype(np.float32) / 32768.0
        if prompt: a = np.concatenate([np.zeros(8000, np.float32), a, np.zeros(8000, np.float32)])      # padding + a name prompt: whisper-tiny otherwise mishears a lone "Amy"
        segs = self.get_stt(name).transcribe(a, print_progress=False, **({'initial_prompt': prompt} if prompt else {}))
        return ' '.join(s.text.strip() for s in segs).strip()

    def get_oww(self):
        if self.oww is None:
            from openwakeword.model import Model
            self.oww = Model(wakeword_models=['hey_jarvis'], inference_framework='onnx')
        return self.oww

    # ---------------------------------------------------------------- command plumbing
    def stdin_loop(self):
        for line in sys.stdin:
            try: self.cmds.put(json.loads(line))
            except Exception: pass
        self.cmds.put({'cmd': 'quit'})

    def handle(self, c):
        k = c.get('cmd')
        if k == 'config': self.cfg = c.get('cfg', {}); emit(ev='config_ok')
        elif k == 'listen': self.want_listen = True
        elif k == 'stop_listen': self.stop_listen = True
        elif k == 'speak':
            if c.get('playOnly'): self.play_only = True
            self.speaker.say(c.get('text', ''), c.get('id'))
        elif k == 'stop_speak': self.speaker.stop()
        elif k == 'inject': self.mic.feed(c['wav'])
        elif k == 'ping': emit(ev='pong')
        elif k == 'quit': self.mic.stop(); self.speaker.stop(); os._exit(0)

    # ---------------------------------------------------------------- main loop
    def need_mic(self):
        if self.speaker.busy() or time.time() - self.speaker.last_end < 0.5:   # 2.8.0: mic gated while AIME talks (+500 ms)
            if getattr(self, 'play_only', False) or not self.cfg.get('bargeIn', False): return False
        elif getattr(self, 'play_only', False): self.play_only = False
        return self.mode == 'listening' or self.want_listen or bool(self.cfg.get('wake')) or (self.cfg.get('bargeIn', True) and self.speaker.busy())

    def run(self):
        threading.Thread(target=self.stdin_loop, daemon=True).start()
        emit(ev='ready', pid=os.getpid())
        while True:
            try:
                while True: self.handle(self.cmds.get_nowait())
            except queue.Empty: pass
            if self.want_listen and self.mode != 'listening': self.begin_listen('ptt'); self.want_listen = False
            if self.need_mic():
                if not self.mic.on:
                    self.mic.start(self.cfg.get('micDevice', 'default')); emit(ev='mic', on=True, via=getattr(self.mic, 'via', '')); self.floor = 0.0; self.raw_floor = 0.0; self.applied_gain = 1.0
            elif self.mic.on:
                self.mic.stop(); emit(ev='mic', on=False); self.pre = []; self.seg = []
            if not self.mic.on: time.sleep(0.05); continue
            fr = self.mic.get(0.1)
            if fr is None: continue
            try: self.on_frame(fr)
            except Exception as e: emit(ev='error', msg=f'audio loop: {e}'); time.sleep(0.2)

    def on_frame(self, fr):
        raw = float(np.sqrt(np.mean(fr.astype(np.float32) ** 2)))
        self.raw_floor = raw if self.raw_floor <= 0 else (0.97 * self.raw_floor + 0.03 * raw if raw < self.raw_floor * 1.3 else self.raw_floor * 1.002)
        g = mic_gain_for(self.raw_floor, self.cfg.get('micGain', 'auto'))
        if abs(g - self.applied_gain) > 0.02: self.applied_gain = g; self.floor = 0.0
        if abs(g - 1.0) >= 0.02: fr = np.clip(fr.astype(np.float32) * g, -32767, 32767).astype(np.int16)
        rms = float(np.sqrt(np.mean(fr.astype(np.float32) ** 2)))
        if self.speaker.busy():
            if getattr(self, 'play_only', False) or not self.cfg.get('bargeIn', False): return
            return self.barge_check(fr, rms)
        self.calib = []; self.barge = 0; self.echo_c = None; self._sp_prev = False; self.bt0 = 0.0; self.bk = 0
        if time.time() - self.speaker.last_end < 0.7: return          # don't hear our own tail
        if self.cfg.get('wake') and time.time() - self.speaker.last_end < 1.5 and self.mode != 'listening': return   # 2.8.0: no wake word from our own voice
        if self.mode == 'listening': return self.listen_frame(fr, rms)
        if self.cfg.get('wake'): return self.wake_frame(fr, rms)

    # ---------------------------------------------------------------- speech / silence decision
    def is_speech(self, fr, rms, vad_thr=0.5):
        """Silero VAD OR loudness well above an adaptive noise floor. Silero alone misses speech on a very hot / noisy mic
        (it then never ends the utterance or never starts it), so loudness relative to the room keeps both working."""
        p = float(self.get_vad().predict(fr, frame_size=FRAME))
        f = self.floor
        if f <= 0: self.floor = f = max(rms, 50.0)
        elif rms < f * 1.3: self.floor = f = 0.97 * f + 0.03 * rms        # follow the room down quickly
        else: self.floor = f = f * 1.002                                  # and up slowly (speech must not become the floor)
        ratio = 1.2 if f > 8000 else 2.0          # a slammed floor can never double; a smaller step still counts as speech
        loud = rms > max(f * ratio, 400.0 if f < 8000 else f * 1.1)
        return p > vad_thr or loud, p

    # ---------------------------------------------------------------- listening (one utterance)
    def begin_listen(self, source, preroll=None):
        self.mode = 'listening'; self.source = source; self.seg = list(preroll or []); self.speech = bool(preroll); self.silence = 0; self.t_listen = time.time(); self.stop_listen = False
        self.get_vad().reset_states() if hasattr(self.get_vad(), 'reset_states') else None
        emit(ev='state', v='listening', source=source)

    def listen_frame(self, fr, rms):
        talking, p = self.is_speech(fr, rms); emit(ev='level', v=min(1.0, rms / 4000.0)) if self.heard % 3 == 0 else None; self.heard += 1
        self.seg.append(fr)
        if talking: self.speech = True; self.silence = 0
        elif self.speech: self.silence += 1
        el = time.time() - self.t_listen
        end = self.stop_listen or (self.speech and self.silence * FRAME / SR >= float(self.cfg.get('endSilence', 0.9))) or el > float(self.cfg.get('maxUtterance', 15)) or (not self.speech and el > float(self.cfg.get('noSpeechTimeout', 7)))
        if end: self.finish_listen()

    def finish_listen(self):
        seg = self.seg; spoke = self.speech; self.seg = []; self.mode = 'idle'; self.speech = False; self.stop_listen = False
        emit(ev='state', v='thinking')
        text = ''; reason = ''; dur = len(seg) * FRAME / SR
        if dur > 0.5 or (spoke and dur > 0.3):              # even if the detector never saw speech, let whisper judge (noisy mics)
            try: text = self.transcribe(np.concatenate(seg), self.cfg.get('sttModel', 'base.en'))
            except Exception as e: emit(ev='error', msg=f'speech recognition failed: {e}'); reason = 'stt-error'
        else: reason = 'too-short'
        raw = text
        if HALLU.match(text or ''): text = ''; reason = reason or ('no-speech' if not raw.strip() else 'filtered')
        if text and is_echo(text, getattr(self.speaker, 'recent', [])): text = ''; reason = 'echo'   # 2.8.0: that was AIME's own voice
        emit(ev='transcript', text=text, source=self.source, final=True, reason=reason, raw=raw[:80], secs=round(dur, 1), detected=bool(spoke), floor=round(self.floor), gain=round(self.applied_gain, 3))
        emit(ev='state', v='idle')

    # ---------------------------------------------------------------- wake word
    def wake_frame(self, fr, rms):
        if time.time() < self.wake_cool: return
        if self.cfg.get('wakeEngine') == 'openwakeword': return self.oww_frame(fr)
        talking, p = self.is_speech(fr, rms, 0.55)
        if p > 0.3: dbg(vad=round(float(p), 2))
        self.pre.append(fr); self.pre = self.pre[-10:] if not self.speech else self.pre
        if talking:
            if not self.speech: self.speech = True; self.seg = list(self.pre); self.silence = 0
            else: self.seg.append(fr); self.silence = 0
        elif self.speech:
            self.seg.append(fr); self.silence += 1
            if self.silence * FRAME / SR >= 0.6 or len(self.seg) * FRAME / SR > 9: self.spot()
        if self.speech and len(self.seg) * FRAME / SR > 10: self.spot()

    def spot(self):
        seg = self.seg; self.seg = []; self.speech = False; self.silence = 0; self.pre = []
        dur = len(seg) * FRAME / SR
        if dur < 0.25 or dur > 10: return
        try: text = self.transcribe(np.concatenate(seg), 'tiny.en', prompt='Amy. Hey Amy, what is the weather?')
        except Exception as e: emit(ev='error', msg=f'wake spotting failed: {e}'); return
        dbg(spot=text, dur=round(dur, 2))
        if is_echo(text, getattr(self.speaker, 'recent', [])): return
        idx, rest = wake_match(text, self.cfg.get('wakeSpelling'))
        if idx is None: return
        self.wake_cool = time.time() + 1.0; emit(ev='wake', text=text)
        if len(rest.split()) >= 2: emit(ev='transcript', text=rest, source='wake', final=True)         # "Amy, what time is it": the command came with the name
        else: self.begin_listen('wake')

    def oww_frame(self, fr):
        self.pre.append(fr)
        if len(self.pre) < 3: return
        buf = np.concatenate(self.pre[:3]); self.pre = self.pre[3:]                    # 3 x 30 ms ~ 90 ms
        sc = self.get_oww().predict(buf[:1280] if len(buf) >= 1280 else np.pad(buf, (0, 1280 - len(buf))))
        if max(sc.values() or [0]) > float(self.cfg.get('wakeThreshold', 0.6)):
            self.wake_cool = time.time() + 1.5; emit(ev='wake', text='hey jarvis'); self.begin_listen('wake')

    # ---------------------------------------------------------------- barge-in
    def barge_check(self, fr, rms):
        """Tell the user's voice from our own echo. We know exactly what we are playing (sp.env), so we learn how
        loud it comes back in the mic (c) and how late (lag) from the first ~1 s, then barge in only on speech
        clearly louder than that expected echo (headset: c is ~0, so any real speech counts)."""
        if not self.cfg.get('bargeIn', True): return
        sp = self.speaker; now = time.time()
        self.pre = (self.pre + [fr])[-30:]
        if not sp.t0: return                                            # nothing audible yet
        if not self.bt0: self.bt0 = now
        tm = self.bt0 + self.bk * 0.03; self.bk += 1                   # frame clock: immune to delivery jitter
        if self.echo_c is None:
            self.calib.append((tm, rms))
            if tm - sp.t0 < 1.0: return
            best = (-1.0, 0.0, 0.0)
            for k in range(-4, 21):                                     # lag -120 ms .. +600 ms
                lag = k * 0.03; e = np.array([sp.env_at(t - lag) for t, _ in self.calib]); m = np.array([r for _, r in self.calib])
                if e.std() < 1e-3 or m.std() < 1e-3: continue
                r = float(np.corrcoef(e, m)[0, 1])
                if r > best[0]: best = (r, lag, float(max(0.0, (e * m).sum() / (e * e).sum())))
            self.echo_lag = best[1]; self.echo_c = min(3.0, best[2]) if best[0] > 0.5 else (0.0 if float(np.mean([r for _, r in self.calib])) < 300 else 1.0)
            dbg(calib_corr=round(best[0], 2), lag=round(self.echo_lag, 2), c=round(self.echo_c, 2)); return
        p = self.get_vad().predict(fr, frame_size=FRAME)
        thr = 500.0 + 1.5 * self.echo_c * sp.env_at(tm - self.echo_lag)
        if p > 0.3: dbg(barge_vad=round(float(p), 2), rms=round(rms), thr=round(thr), n=self.barge)
        self.barge = self.barge + 1 if (p > 0.7 and rms > thr) else max(0, self.barge - 1)
        if self.barge >= 8:                                             # ~240 ms of real speech over our own voice
            self.barge = 0; sp.stop(); emit(ev='barge_in'); pre = list(self.pre[-22:]); self.pre = []; self._sp_prev = False; self.begin_listen('barge', pre)   # keep the onset, drop the older echo-only audio


def main():
    w = Worker(); ppid = os.getppid()
    def bye(*_):
        try: w.mic.stop()
        except Exception: pass
        try: w.speaker.stop()
        except Exception: pass
        os._exit(0)
    for sg in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP): signal.signal(sg, bye)
    _die_with_parent(signal.SIGTERM)                                   # GUI gone (even killed) -> we stop, and our audio children with us
    def watch():
        while True:
            time.sleep(1)
            if os.getppid() != ppid: bye()
    threading.Thread(target=watch, daemon=True).start()
    w.run()


if __name__ == '__main__':
    main()
