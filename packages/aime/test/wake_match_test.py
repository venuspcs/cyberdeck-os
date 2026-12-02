"""Wake-word text matching: what whisper writes for "Amy" must wake AIME; ordinary speech must not. Pure text, no audio needed."""
import os, re, sys
src = open(os.path.join(os.path.dirname(__file__), '..', 'desktop', 'jarvis', 'voice', 'worker.py')).read()
ns = {'re': re}
exec(src[src.index('WAKE_RE ='):src.index('\n', src.index('WAKE_RE ='))], ns)
exec(src[src.index('def wake_match'):src.index('def pron(t):')], ns)
m = ns['wake_match']; fails = 0
for t, rest in [('Amy.', ''), ('Aimee', ''), ('Amie?', ''), ('AIME', ''), ('A.I.M.E.', ''), ('A-I-M-E, are you there?', 'are you there'), ('A I M E', ''),
                ('Hey Amy', ''), ('hey amy', ''), ('Hello AIME, you there?', 'you there'), ('Hello, Amy, you there?', 'you there'), ("Amy's there?", 'there'),
                ('Hey, Amy, what is 2 plus 2?', 'what is 2 plus 2')]:
    i, r = m(t); good = i is not None and r == rest; fails += not good; print(('ok   ' if good else 'FAIL ') + f'wakes on {t!r} -> {r!r}')
for t in ['I aim to please', 'Write a hello world program', 'Hello there', 'What time is it?', 'The game is on']:
    i, _ = m(t); good = i is None; fails += not good; print(('ok   ' if good else 'FAIL ') + f'ignores {t!r}')
sys.exit(1 if fails else 0)
