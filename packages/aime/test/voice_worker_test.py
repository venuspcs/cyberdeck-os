"""Voice worker end-to-end test with synthetic audio (no microphone/speaker needed).
Needs the voice components installed (see desktop/jarvis/voice/deps.py); skips otherwise.
env: AIME_VOICE_PY (voice venv python), AIME_VOICE_DIR (data dir holding voices/ and voice/whisper/)."""
import json, os, queue, subprocess, sys, tempfile, threading, time
DATA = os.environ.get('AIME_VOICE_DIR') or os.path.expanduser('~/.local/share/aime')
PY = os.environ.get('AIME_VOICE_PY') or os.path.join(DATA, 'voice', 'venv', 'bin', 'python')
WORKER = os.path.join(os.path.dirname(__file__), '..', 'desktop', 'jarvis', 'voice', 'worker.py')
if not (os.path.exists(PY) and os.path.isdir(os.path.join(DATA, 'voices')) and os.path.exists(os.path.join(DATA, 'voice', 'whisper', 'ggml-tiny.en.bin'))):
    print('SKIP voice worker test (voice components not installed)'); sys.exit(0)
tmp = tempfile.mkdtemp()
voice = sorted(f for f in os.listdir(os.path.join(DATA, 'voices')) if f.endswith('.onnx'))[0]
gen = f"""
import wave
from piper import PiperVoice
v = PiperVoice.load({os.path.join(DATA, 'voices', voice)!r})
for n, t in [('time','What time is it right now?'), ('wakecmd','Amy, write a hello world program in python.'), ('nowake','Write a hello world program in python please.'), ('amy','Amy.'), ('weather',"What's the weather like today?"), ('stop','Wait, stop, I want to say something else.')]:
    with wave.open({tmp!r} + '/' + n + '.wav', 'wb') as wf: v.synthesize_wav(t, wf)
"""
subprocess.run([PY, '-c', gen], check=True, capture_output=True)
env = dict(os.environ, AIME_VOICE_DEBUG=os.environ.get('AIME_VOICE_DEBUG', ''), AIME_VOICE_TEST='1', AIME_VOICE_NULL_PLAY='1', AIME_VOICE_DIR=DATA, AIME_VOICE_SAVE_TTS=tmp + '/tts.wav')
p = subprocess.Popen([PY, WORKER], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=env)
ev = queue.Queue(); log = []
threading.Thread(target=lambda: [ev.put(json.loads(l)) for l in p.stdout], daemon=True).start()
def send(**c): p.stdin.write(json.dumps(c) + '\n'); p.stdin.flush()
def wait(pred, secs=40):
    t = time.time()
    while time.time() - t < secs:
        try: e = ev.get(timeout=0.5)
        except queue.Empty: continue
        log.append(e)
        if pred(e): return e
    return None
def drain():
    try:
        while True: log.append(ev.get_nowait())
    except queue.Empty: pass
fails = 0
def ok(c, m):
    global fails
    print(('ok   ' if c else 'FAIL ') + m); fails += 0 if c else 1
cfg = dict(voice=voice[:-5], speed=1.0, volume=0.8, bargeIn=True, wake=False, sttModel='tiny.en', endSilence=0.8, noSpeechTimeout=5)
ok(wait(lambda e: e['ev'] == 'ready') is not None, 'worker starts')
send(cmd='config', cfg=cfg); wait(lambda e: e['ev'] == 'config_ok')
time.sleep(1.0); drain(); ok(not any(e['ev'] == 'mic' and e.get('on') for e in log), 'microphone stays closed while idle (wake word off, nothing speaking)')

send(cmd='speak', text='Hello, I am AIME.', id=1); ok(wait(lambda e: e['ev'] == 'speak_done') is not None, 'speaks')
stt = subprocess.run([PY, '-c', f"""
import wave, numpy as np
from pywhispercpp.model import Model
w = wave.open({tmp!r} + '/tts.wav'); sr = w.getframerate(); a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
a = np.interp(np.arange(0, len(a), sr / 16000), np.arange(len(a)), a).astype(np.float32)
m = Model({os.path.join(DATA, 'voice', 'whisper', 'ggml-tiny.en.bin')!r}, print_progress=False, print_realtime=False)
print('HEARD:', ' '.join(s.text for s in m.transcribe(a, print_progress=False)))"""], capture_output=True, text=True).stdout
heard = [l for l in stt.splitlines() if l.startswith('HEARD:')][-1].lower()
import re as _re   # whisper-tiny hears a short name loosely (amy/ami/aimee/aene...) and may contract "I am" to "I'm". It must not hear the letters A-I-M-E or the word 'aim'.
ok(bool(_re.search(r"i(?: am|'m|m) (a[a-z]{1,4}|e[a-z]{1,3}|i[a-z]{1,3})\b", heard)) and not _re.search(r'\baim\b|a\.?\s?i\.?\s?m\.?\s?e\b', heard), f'AIME is pronounced Amy in speech output ({heard.strip()})')

send(cmd='listen'); wait(lambda e: e['ev'] == 'mic' and e.get('on')); time.sleep(0.3); send(cmd='inject', wav=tmp + '/time.wav')
t = wait(lambda e: e['ev'] == 'transcript'); ok(t is not None and 'time' in t['text'].lower(), f'push-to-talk: heard "{t and t["text"]}"')
time.sleep(0.5); drain(); log.clear(); time.sleep(0.8); drain()
ok(not any(e['ev'] == 'mic' and e.get('on') for e in log), 'microphone closes again after the utterance')

send(cmd='config', cfg=dict(cfg, wake=True)); wait(lambda e: e['ev'] == 'mic' and e.get('on')); time.sleep(0.5)
send(cmd='inject', wav=tmp + '/nowake.wav'); time.sleep(5.0); drain()
ok(not any(e['ev'] in ('wake', 'transcript') for e in log), 'no false trigger on speech without the wake word')
log.clear(); send(cmd='inject', wav=tmp + '/wakecmd.wav')
w = wait(lambda e: e['ev'] == 'wake', 25); t = wait(lambda e: e['ev'] == 'transcript', 15)
ok(w is not None and t is not None and 'hello' in t['text'].lower(), f'wake word "Amy" + command in one breath: "{t and t["text"]}"')
time.sleep(1.5); log.clear(); send(cmd='inject', wav=tmp + '/amy.wav'); w = wait(lambda e: e['ev'] == 'wake', 25)
ok(w is not None, 'wake word alone'); send(cmd='inject', wav=tmp + '/weather.wav'); t = wait(lambda e: e['ev'] == 'transcript', 25)
ok(t is not None and 'weather' in t['text'].lower(), f'command after the wake word: "{t and t["text"]}"')

send(cmd='config', cfg=dict(cfg, wake=False)); time.sleep(1.5); log.clear(); drain()
send(cmd='speak', text='This is a long answer. ' * 12, id=2); wait(lambda e: e['ev'] == 'speaking' and e.get('on'))
time.sleep(1.2); send(cmd='inject', wav=tmp + '/stop.wav')
b = wait(lambda e: e['ev'] == 'barge_in', 15); ok(b is not None, 'barge-in: speaking stops when the user talks')
if b is None: print('  events:', [e for e in log if e['ev'] not in ('level',)][-14:])
t = wait(lambda e: e['ev'] == 'transcript', 25); ok(t is not None and any(w in t['text'].lower() for w in ('stop', 'wait', 'want', 'ask', 'else', 'something')), f'barge-in speech is kept and understood: "{t and t["text"]}"')
send(cmd='quit'); time.sleep(0.5)
sys.exit(1 if fails else 0)
