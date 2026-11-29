"""What AIME says aloud: only the reply's prose, cut short; 'stop' phrases are recognised. Pure text, no Qt or audio."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'desktop', 'jarvis'))
from text import spoken_summary as say, STOP_WORDS
fails = 0
def ok(c, m):
    global fails
    print(('ok   ' if c else 'FAIL ') + m); fails += 0 if c else 1
ok(say('It is 6:40 in the morning.') == 'It is 6:40 in the morning.', 'short answer is spoken as is')
plan = '*AIME job 05f2b70f on node (ollama/llama3.2:3b) - pending*  \n📋 **Model plan** for job 05f2b70f\n⬇️ **Suggested downloads**\n1. **mistral:7b** - would download ~4.1 GB\n⏸️ Waiting for you.'
ok('job' not in say(plan).lower() and 'download' not in say(plan).lower(), f'job plans, banners and status lines are never read out ({say(plan)!r})')
code = 'Here you go.\n```python\nprint("hi")\n```\nRun it with `python3 hi.py`.'
ok('print' not in say(code) and say(code).startswith('Here you go.'), 'code blocks are skipped')
ok('http' not in say('See https://example.org/page for more.'), 'links are not read out')
ok('Traceback' not in say('Something failed.\nTraceback (most recent call last):\n  File "x.py", line 1'), 'tool output and logs are skipped')
long = ' '.join(f'Sentence number {i} is here.' for i in range(1, 12))
s = say(long); ok(s.endswith('The rest is on screen.') and s.count('Sentence') <= 4, f'long answers: first sentences, then a pointer to the screen ({s!r})')
for t in ['stop', 'Stop.', 'Amy, stop!', 'okay Amy stop please', 'stop talking', 'be quiet', 'Shut up']: ok(bool(STOP_WORDS.match(t)), f'"{t}" stops her')
for t in ['stop the server and restart it', 'how do I stop a bash loop?', 'what time is it']: ok(not STOP_WORDS.match(t), f'"{t}" is a normal question')
sys.exit(1 if fails else 0)
