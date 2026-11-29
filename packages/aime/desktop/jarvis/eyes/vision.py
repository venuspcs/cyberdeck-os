"""Small local vision model through Ollama. Nothing leaves this computer. The model is loaded for one question and unloaded right after (keep_alive 0).
A model is only ever downloaded after the user replies "download" to the vision plan (see runtime.Runtime.intercept)."""
import base64, json, os, re, urllib.parse, urllib.request

# Small models only (all well under 7B). sizeGB = download size at the default quant.
CATALOG = [
    {'model': 'moondream', 'sizeGB': 1.7, 'paramsB': 1.8, 'why': 'tiny and fast; short, plain descriptions'},
    {'model': 'qwen2.5vl:3b', 'sizeGB': 3.2, 'paramsB': 3.8, 'why': 'best at reading text and UI on screen'},
    {'model': 'gemma3:4b', 'sizeGB': 3.3, 'paramsB': 4.3, 'why': 'good all-round descriptions'},
]
SYSTEM = ('You describe screenshots for the person who owns this computer. Be accurate and concise. Read out visible text, error messages, window titles and numbers exactly. '
          'Say which application or window is in front. If something is unclear or cut off, say so instead of guessing.')
DEFAULT_Q = 'What is on my screen? Mention the main window or app, any visible text or errors, and what I seem to be doing.'


def _loopback(u):
    try: host = (urllib.parse.urlparse(u).hostname or '').lower()
    except ValueError: return False
    return host in ('127.0.0.1', 'localhost', '::1', '0.0.0.0')


def base_url(c=None):
    c = c or {}
    u = c.get('ollama') or os.environ.get('AIME_OLLAMA_URL') or os.environ.get('OLLAMA_HOST') or 'http://127.0.0.1:11434'
    if '://' not in u: u = 'http://' + u
    if _loopback(u) or c.get('allowRemote') is True: return u
    raise RuntimeError('Screen vision only talks to Ollama on this computer.')


def call(base, path, body=None, timeout=20, stream=False):
    req = urllib.request.Request(base.rstrip('/') + path, data=json.dumps(body).encode() if body is not None else None, headers={'content-type': 'application/json'}, method='POST' if body is not None else 'GET')
    r = urllib.request.urlopen(req, timeout=timeout)
    return r if stream else json.loads(r.read().decode() or '{}')


def free_gb():
    try:
        for ln in open('/proc/meminfo'):
            if ln.startswith('MemAvailable:'): return round(int(ln.split()[1]) / 1048576, 1)
    except Exception: pass
    return 0.0


def installed(base):
    """[{model, sizeGB}] of installed models that can see pictures."""
    out = []
    for m in call(base, '/api/tags').get('models', []):
        name = m.get('name') or m.get('model')
        try: info = call(base, '/api/show', {'model': name}, timeout=10)
        except Exception: continue
        caps = info.get('capabilities') or []; fam = ' '.join((info.get('details') or {}).get('families') or [])
        if 'vision' in caps or re.search(r'clip|mllama|siglip', fam): out.append({'model': name, 'sizeGB': round((m.get('size') or 0) / 1e9, 1)})
    return out


def plan(cfg, base, ram=None):
    """Mirror of the job plan: what is installed, what could be suggested, what fits. Never downloads."""
    ram = free_gb() if ram is None else ram
    try: have = installed(base)
    except Exception as e: return {'error': f'Ollama is not reachable at {base} ({e})', 'have': [], 'suggest': [], 'lines': [f'👁 **Vision plan**: Ollama is not reachable at `{base}`. Start Ollama, then try again.'], 'model': None}
    want = cfg.get('model') or ''; pick = next((h for h in have if h['model'] == want), have[0] if have else None)
    have_names = {h['model'].split(':')[0] for h in have} | {h['model'] for h in have}
    sug = [dict(c, fits=ram >= c['sizeGB'] + 2.0) for c in CATALOG if c['model'] not in have_names and c['model'].split(':')[0] not in have_names]
    lines = ['👁 **Vision plan** (screen vision runs entirely on this computer)']
    if pick: lines.append(f'✅ Will use **{pick["model"]}** ({pick["sizeGB"]} GB, installed). It is loaded for one question and unloaded right after.')
    else:
        lines.append('No vision model is installed yet. Suggested downloads (nothing is downloaded until you say so):')
        for i, c in enumerate(sug, 1): lines.append(f'{i}. **{c["model"]}** — would download ~{c["sizeGB"]} GB — {c["why"]} — {"fits in free RAM" if c["fits"] else "needs more free RAM"} ({ram} GB free)')
        ok = [c for c in sug if c['fits']]
        if ok: lines.append(f'⏸️ Reply **`download`** to fetch **{ok[0]["model"]}** (or `download <name>`), or `skip`.')
        else: lines.append('Nothing fits in the free memory right now: close something and ask again.')
    return {'model': pick['model'] if pick else None, 'have': have, 'suggest': sug, 'lines': lines, 'ram': ram}


def pull(base, model, progress=lambda pct, text: None):
    r = call(base, '/api/pull', {'model': model, 'stream': True}, timeout=3600, stream=True)
    last = ''
    for raw in r:
        try: d = json.loads(raw.decode())
        except Exception: continue
        if d.get('error'): raise RuntimeError(d['error'])
        t, c = d.get('total'), d.get('completed')
        pct = int(100 * c / t) if t and c is not None else None
        if (d.get('status') or '') + str(pct) != last: last = (d.get('status') or '') + str(pct); progress(pct, d.get('status') or '')


def unload_others(base):
    try:
        for m in call(base, '/api/ps').get('models', []): call(base, '/api/generate', {'model': m.get('name') or m.get('model'), 'keep_alive': 0}, timeout=30)
    except Exception: pass


def describe(cfg, base, model, image_path, question=None):
    """One question about one picture. Returns the answer text. Raises RuntimeError with a plain reason."""
    need = max(float(cfg.get('minFreeGB') or 0), next((c['sizeGB'] + 2.0 for c in CATALOG if c['model'] == model), 4.0))
    if free_gb() < need:
        unload_others(base)
        if free_gb() < need: raise RuntimeError(f'not enough free memory to load the vision model ({free_gb()} GB free, {need:.0f} GB needed). Close something and ask again.')
    img = base64.b64encode(open(image_path, 'rb').read()).decode()
    body = {'model': model, 'stream': False, 'keep_alive': 0, 'options': {'temperature': 0.2, 'repeat_penalty': 1.2, 'num_predict': int(cfg.get('maxTokens') or 400)},
            'messages': [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': (question or DEFAULT_Q).strip(), 'images': [img]}]}
    try: d = call(base, '/api/chat', body, timeout=int(cfg.get('timeoutSec') or 180))
    except Exception as e: raise RuntimeError(f'the vision model did not answer ({e})')
    text = ((d.get('message') or {}).get('content') or '').strip()
    if not text: raise RuntimeError('the vision model returned nothing')
    return text


LOOK = re.compile(r"\b(look(ing)? at|see|check|read|describe|what(?:'s| is| are)(?: on| in)?|show me|tell me what(?:'s| is)(?: on)?|can you see)\b[^.?!]{0,40}\b(my |the |this )?(screen|display|monitor|desktop|window|screenshot)\b|\bscreenshot\b|\bwhat am i (looking at|doing)\b", re.I)


def parse_request(text):
    """(question, mode) when the text asks AIME to look at the screen, else None. mode: None (use the setting), 'active' or 'ask'."""
    t = text.strip()
    if len(t) > 400 or not LOOK.search(t): return None
    mode = 'active' if re.search(r'\b(this|the active|current|front) window\b', t, re.I) else 'ask' if re.search(r'\b(part|region|area|section) of (my|the) screen|select (a|an) (region|area)\b', t, re.I) else None
    return t, mode
