"""How often the desktop window should ask the local service while it is idle.

No Qt here. The window uses these so an unchanged idle desktop does not
rebuild tables or wake a timer every couple of seconds.
"""

ACTIVE_MS = 2000
IDLE_MS = 30000


def poll_interval_ms(active):
    return ACTIVE_MS if active else IDLE_MS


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
