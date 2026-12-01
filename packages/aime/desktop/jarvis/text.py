"""What AIME 'says': assistant prose with markdown, code and progress/status lines removed. Used for captions, the mini transcript and (later) speech."""
import re

_STATUS = re.compile(r'^\s*(?:[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF]\uFE0F?|[⏳▶✅❌🧭📋⬇ℹ⚠🔐🤔🛑🔄✏📖🔍🔧🔒🧹⬆⏸])')
_FENCE = re.compile(r'```.*?```', re.S)


def speakable(text):
    text = _FENCE.sub(' ', text or '')
    keep = []
    for ln in text.split('\n'):
        if not ln.strip() or _STATUS.match(ln) or ln.strip().startswith(('#', '|', '>', '---')): continue
        keep.append(ln)
    t = ' '.join(keep)
    t = re.sub(r'`([^`]*)`', r'\1', t); t = re.sub(r'\*\*?([^*]+)\*\*?', r'\1', t); t = re.sub(r'_([^_]+)_', r'\1', t); t = re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', t)
    return re.sub(r'\s+', ' ', t).strip()


def pronounce(text):
    """TTS lexicon: AIME is said "Amy"."""
    return re.sub(r'\bAIME\b', 'Amy', text or '', flags=re.I)


_BANNER = re.compile(r'^\s*\*[^*].*\*\s*$')                        # *router / job banner* lines (italic status)
_LOGLINE = re.compile(r'^\s*(?:\$ |>>>|\[[\w:. -]+\]|(?:INFO|WARN|ERROR|DEBUG)\b|[\w.-]+\.(?:py|js|mjs|ts|sh|json|log):\d+|Traceback|at \S+ \()', re.I)
_URL = re.compile(r'https?://\S+|www\.\S+'); _PATH = re.compile(r'(?<!\w)(?:~|\.{0,2})/(?:[\w.@-]+/)*[\w.@-]+')
STOP_WORDS = re.compile(r"^\W*(?:(?:hey\s+|ok(?:ay)?\s+)?(?:amy|aime|aimee|amie)[\s,.!]*)?(?:stop|stop it|stop talking|be quiet|quiet|shut up|enough|cancel|never ?mind|that'?s enough)(?:\s+(?:amy|aime|please|now))*\W*$", re.I)


def spoken_summary(text, max_sentences=4, max_chars=320):
    """The words AIME actually says for one reply: only the reply's prose (no code, tool output, logs, banners, links or paths),
    cut to the first few sentences; anything longer ends with a pointer to the screen."""
    text = _FENCE.sub(' ', text or '')
    keep = []; status = False; prose = False
    for ln in text.split('\n'):
        if ln.startswith('    ') or ln.startswith('\t'): continue
        s = ln.strip()
        if s and (_STATUS.match(s) or _BANNER.match(s)): status = True; continue
        if not s or _LOGLINE.match(s) or s.startswith(('#', '|', '>', '---', '```')): continue
        item = re.match(r'^\s*(?:[-*•]|\d+[.)])\s+', ln); prose = prose or not item
        keep.append(ln[item.end():] if item else ln)
    if status and not prose: return 'The details are on screen.'      # a job plan / progress report: nothing conversational to read out
    t = ' '.join(keep)
    t = re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', t); t = _URL.sub('', t); t = _PATH.sub('', t)
    t = re.sub(r'`([^`]*)`', r'\1', t); t = re.sub(r'\*\*?([^*]+)\*\*?', r'\1', t); t = re.sub(r'(?<!\w)_([^_]+)_(?!\w)', r'\1', t)
    t = re.sub(r'[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F]', '', t); t = re.sub(r'\s+', ' ', t).strip()
    if not t: return ''
    sents = re.findall(r'.+?(?:[.!?](?=\s|$)|$)', t); out = ''
    for i, s in enumerate(x.strip() for x in sents if x.strip()):
        if i >= max_sentences or (out and len(out) + len(s) > max_chars): return out.strip() + ' The rest is on screen.'
        out += ' ' + s
    out = out.strip()
    if len(out) > max_chars + 80: out = out[:max_chars].rsplit(' ', 1)[0] + '… The rest is on screen.'
    return out
