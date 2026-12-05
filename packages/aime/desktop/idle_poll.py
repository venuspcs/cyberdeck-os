"""How often the desktop window should ask the local service while it is idle.

No Qt here. The window uses these so an unchanged idle desktop does not
rebuild tables or wake a timer every couple of seconds.
"""

ACTIVE_MS = 2000
IDLE_MS = 30000


def poll_interval_ms(active):
    return ACTIVE_MS if active else IDLE_MS


def busy_count(value):
    """Local and peer busy cells are both a count. False and 0 are the same."""
    if isinstance(value, bool):
        return 1 if value else 0
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def model_from_choice(text, auto_label):
    """A menu row becomes {provider, model}. aime and auto stay the router."""
    t = (text or '').strip()
    if not t or t == auto_label or t.lower() in ('aime', 'auto'):
        return {'provider': 'auto', 'model': 'auto'}
    if '/' not in t:
        return {'provider': 'ollama', 'model': t}
    provider, name = t.split('/', 1)
    if provider in ('auto', 'aime', 'aime-agent') or name in ('',):
        if name in ('auto', 'aime', ''):
            return {'provider': 'auto', 'model': 'auto'}
        return {'provider': 'ollama', 'model': name}
    return {'provider': provider, 'model': name}


def go_message(model_text, suggestion, auto_label):
    """Go uses the model the user picked, not the one the plan already chose."""
    sug = (suggestion or '').strip()
    if sug:
        return 'go ' + sug
    choice = model_from_choice(model_text, auto_label)
    if choice['provider'] == 'auto':
        return 'go'
    return 'go %s/%s' % (choice['provider'], choice['model'])


def pairing_label(has_key, fingerprint='', shown_secret=''):
    if shown_secret:
        state = shown_secret
    elif has_key:
        state = 'set'
    else:
        state = 'not set'
    extra = ('  (fingerprint %s)' % fingerprint) if fingerprint else ''
    return 'Pairing code: ' + state + extra


def replace_still_line(text, line):
    import re
    line = ' '.join((line or '').split())
    body = text or ''
    if '⏳ still working' in body:
        return re.sub(r'⏳ still working…[^\n]*', line, body, count=1)
    if not body:
        return line + '\n'
    if body.endswith('\n'):
        return body + line + '\n'
    return body + '\n' + line + '\n'


def apply_still_delta(text, delta):
    """A new still-working note replaces the previous one instead of adding a line."""
    if delta and '⏳ still working' in delta:
        return replace_still_line(text, delta)
    return (text or '') + (delta or '')


def read_chat_delta(event):
    """Ollama puts hidden reasoning in delta.reasoning and the answer in delta.content."""
    if not isinstance(event, dict):
        return ('', '', '')
    choice = (event.get('choices') or [{}])[0] or {}
    delta = choice.get('delta') or {}
    content = delta.get('content') or ''
    reasoning = delta.get('reasoning') or delta.get('thinking') or ''
    model = event.get('model') or ''
    if content:
        return ('content', content, model)
    if reasoning:
        return ('thinking', reasoning, model)
    return ('', '', model)


def apply_chat_delta(text, delta, thinking=False):
    """A thinking note is replaced. The answer replaces that note instead of sitting under it."""
    import re
    if thinking:
        line = (delta or 'thinking…').strip() or 'thinking…'
        if 'thinking…' not in line:
            line = line + ' thinking…'
        body = text or ''
        if 'thinking…' in body:
            return re.sub(r'(?m)^.*thinking….*$', line, body, count=1)
        return line
    body = re.sub(r'(?m)^.*thinking….*\n?', '', text or '')
    return body + (delta or '')


def finish_chat_text(text, model='', reason='', saw_content=False, saw_thinking=False):
    """An empty stream names the model and why. It never says there was no reply."""
    import re
    name = (model or 'the model').strip() or 'the model'
    if saw_content:
        body = re.sub(r'(?m)^.*thinking….*\n?', '', text or '')
        if body.strip():
            return body
    why = (reason or '').strip()
    if not why:
        why = 'thinking only' if saw_thinking else 'the stream ended with no answer'
    return f'{name}: {why}'


def model_name(model):
    """A job model may be {provider, model} or a plain string left by an older write."""
    provider, name = model_parts(model)
    return name or provider


def model_parts(model):
    if isinstance(model, dict):
        return model.get("provider") or "", model.get("model") or ""
    if isinstance(model, str):
        text = model.strip()
        if "/" in text:
            provider, name = text.split("/", 1)
            return provider, name
        return "", text
    return "", ""


def poll_is_active(res, streams=0):
    """True while a job, a root request, or a chat stream needs a fast refresh."""
    if streams:
        return True
    if not isinstance(res, dict) or res.get("status") is None:
        return False
    for job in res.get("jobs") or []:
        if isinstance(job, dict) and job.get("status") in ("running", "pending"):
            return True
    if res.get("root"):
        return True
    return False


def job_row(job):
    """One jobs-table row. A string model or a junk row becomes blanks, never an exception."""
    if not isinstance(job, dict):
        return (None, None, None, False, None, "", "")
    try:
        return (
            job.get("id"),
            job.get("project"),
            job.get("status"),
            bool(job.get("awaiting")),
            job.get("assignment") or job.get("node"),
            model_name(job.get("model")),
            (job.get("task") or "")[:70] if isinstance(job.get("task"), str) else "",
        )
    except Exception:
        return (job.get("id"), None, None, False, None, "", "")


def poll_fingerprint(res):
    """Hashable picture of the fields the idle window paints. None if the service is down."""
    if not isinstance(res, dict) or res.get("status") is None:
        return None
    status = res["status"] if isinstance(res.get("status"), dict) else {}
    me = status.get("self") if isinstance(status.get("self"), dict) else {}

    jobs = tuple(job_row(job) for job in (res.get("jobs") or []))
    peers = tuple(
        (
            peer.get("name"),
            peer.get("url"),
            peer.get("ramAvailGB"),
            peer.get("vramFreeGB"),
            len(peer.get("models") or []),
            peer.get("busy"),
            peer.get("load"),
        )
        for peer in (status.get("peers") or [])
        if isinstance(peer, dict)
    )
    root = tuple(sorted((item.get("id"), item.get("command")) for item in (res.get("root") or []) if isinstance(item, dict)))
    projects = tuple(
        (project.get("name"),) + model_parts(project.get("model"))
        for project in (res.get("projects") or [])
        if isinstance(project, dict)
    )
    models = tuple(model_parts(model) for model in (res.get("models") or []))
    me_row = (
        me.get("name"),
        me.get("ramAvailGB"),
        me.get("vramFreeGB"),
        len(me.get("models") or []),
        me.get("busy"),
        me.get("load"),
    )
    return (me_row, jobs, peers, root, projects, models)


def orb_should_animate(state, reduced, visible, minimized):
    """The status orb paints hundreds of dots. Leave it still while idle."""
    return bool(visible) and not reduced and not minimized and state != "idle"
