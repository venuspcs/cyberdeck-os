"""Real-audio loopback test: PipeWire null sink as both speaker and microphone (silent, nothing reaches real speakers or mics).
Exercises parecord capture, paplay output, Silero VAD, wake word, push-to-talk and barge-in with genuine echo. Skips without PipeWire/PulseAudio tools."""
import json, os, queue, shutil, subprocess, sys, tempfile, threading, time
DATA = os.environ.get('AIME_VOICE_DIR') or os.path.expanduser('~/.local/share/aime')
PY = os.path.join(DATA, 'voice', 'venv', 'bin', 'python'); WORKER = os.path.join(os.path.dirname(__file__), '..', 'desktop', 'jarvis', 'voice', 'worker.py')
if not (shutil.which('pactl') and shutil.which('paplay') and shutil.which('parecord') and os.path.exists(PY) and os.path.exists(os.path.join(DATA, 'voice', 'whisper', 'ggml-tiny.en.bin'))):
    print('SKIP voice loopback test (needs pactl/paplay/parecord and the voice components)'); sys.exit(0)
mod = subprocess.run(['pactl', 'load-module', 'module-null-sink', 'sink_name=aime_test', 'sink_properties=device.description=AIME-test'], capture_output=True, text=True).stdout.strip()
if not mod.isdigit(): print('SKIP voice loopback test (cannot create a null sink)'); sys.exit(0)
tmp = tempfile.mkdtemp(); voice = sorted(f for f in os.listdir(os.path.join(DATA, 'voices')) if f.endswith('.onnx'))[0]
fails = 0; p = None
try:
    subprocess.run([PY, '-c', f"""
import wave, numpy as np
from piper import PiperVoice
v = PiperVoice.load({os.path.join(DATA, 'voices', voice)!r})
for n, t, g in [('wake', 'Amy, tell me a joke about computers.', 1.0), ('ptt', 'What is the capital of France?', 1.0), ('stop', 'Wait, stop, I want to ask something else.', 3.0)]:
    with wave.open({tmp!r} + '/' + n + '.wav', 'wb') as wf: v.synthesize_wav(t, wf)
    w = wave.open({tmp!r} + '/' + n + '.wav'); a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) * g; sr = w.getframerate(); w.close()
    with wave.open({tmp!r} + '/' + n + '.wav', 'wb') as wf: wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr); wf.writeframes(np.clip(a, -32767, 32767).astype(np.int16).tobytes())
"""], check=True, capture_output=True)
    env = dict(os.environ, AIME_VOICE_DIR=DATA, PULSE_SINK='aime_test', PULSE_SOURCE='aime_test.monitor')
    p = subprocess.Popen([PY, WORKER], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=env)
    ev = queue.Queue(); log = []
    threading.Thread(target=lambda: [ev.put(json.loads(l)) for l in p.stdout], daemon=True).start()
    def send(**c): p.stdin.write(json.dumps(c) + '\n'); p.stdin.flush()
    def play(n): return subprocess.Popen(['paplay', '--device=aime_test', f'{tmp}/{n}.wav'])
    def wait(pred, secs=40):
        t = time.time()
        while time.time() - t < secs:
            try: e = ev.get(timeout=0.5)
            except queue.Empty: continue
            log.append(e)
            if pred(e): return e
    def ok(c, m):
        global fails
        print(('ok   ' if c else 'FAIL ') + m); fails += 0 if c else 1
    cfg = dict(voice=voice[:-5], speed=1.0, volume=0.8, bargeIn=True, wake=False, sttModel='tiny.en', endSilence=0.8, noSpeechTimeout=8, micDevice='default')
    wait(lambda e: e['ev'] == 'ready'); send(cmd='config', cfg=cfg); wait(lambda e: e['ev'] == 'config_ok')
    send(cmd='listen'); ok(wait(lambda e: e['ev'] == 'mic' and e.get('on'), 10) is not None, 'real microphone capture (parecord) opens for push-to-talk'); time.sleep(0.5); play('ptt')
    t = wait(lambda e: e['ev'] == 'transcript', 40); ok(t is not None and 'france' in t['text'].lower(), f'push-to-talk through real audio: "{t and t["text"]}"')
    ok(wait(lambda e: e['ev'] == 'mic' and not e.get('on'), 10) is not None, 'microphone closes after the utterance')
    send(cmd='config', cfg=dict(cfg, wake=True)); wait(lambda e: e['ev'] == 'mic' and e.get('on'), 10); time.sleep(0.8); play('wake')
    w = wait(lambda e: e['ev'] == 'wake', 40); t = wait(lambda e: e['ev'] == 'transcript', 30)
    ok(w is not None and t is not None and 'joke' in t['text'].lower(), f'wake word + command through real audio: "{t and t["text"]}"')
    send(cmd='config', cfg=cfg); wait(lambda e: e['ev'] == 'mic' and not e.get('on'), 10); time.sleep(1)
    send(cmd='speak', text='Here is a rather long answer so that you have plenty of time to interrupt me. ' * 4, id=9); wait(lambda e: e['ev'] == 'speaking' and e.get('on'), 20)
    time.sleep(1.8); play('stop')
    b = wait(lambda e: e['ev'] == 'barge_in', 25); ok(b is not None, 'barge-in over our own voice (real echo through the sink)')
    t = wait(lambda e: e['ev'] == 'transcript', 30); # the user's first words overlap our own voice at equal level (worst case), so only part is recovered; the rest is clean once playback stops
    ok(t is not None and any(w in t['text'].lower() for w in ('stop', 'wait', 'want', 'ask', 'else', 'something')), f'interrupting speech kept: "{t and t["text"]}"')
    send(cmd='quit')
finally:
    if p and p.poll() is None: p.kill()
    subprocess.run(['pactl', 'unload-module', mod], capture_output=True)
sys.exit(1 if fails else 0)
