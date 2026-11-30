"""How often the desktop window should ask the local service while it is idle.

No Qt here. The window uses these so an unchanged idle desktop does not
rebuild tables or wake a timer every couple of seconds.
"""

ACTIVE_MS = 2000
IDLE_MS = 30000


def poll_interval_ms(active):
    return ACTIVE_MS if active else IDLE_MS


def poll_is_active(res, streams=0):
    """True while a job, a root request, or a chat stream needs a fast refresh."""
    if streams:
        return True
    if not res or res.get("status") is None:
        return False
    for job in res.get("jobs") or []:
        if job.get("status") in ("running", "pending"):
            return True
    if res.get("root"):
        return True
    return False


def poll_fingerprint(res):
    """Hashable picture of the fields the idle window paints. None if the service is down."""
    if not res or res.get("status") is None:
        return None
    status = res["status"]
    me = status.get("self") or {}

    def job_row(job):
        model = job.get("model") or {}
        return (
            job.get("id"),
            job.get("project"),
            job.get("status"),
            bool(job.get("awaiting")),
            job.get("node"),
            model.get("model"),
            (job.get("task") or "")[:70],
        )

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
    )
    root = tuple(sorted((item.get("id"), item.get("command")) for item in (res.get("root") or [])))
    projects = tuple(
        (
            project.get("name"),
            (project.get("model") or {}).get("provider"),
            (project.get("model") or {}).get("model"),
        )
        for project in (res.get("projects") or [])
    )
    models = tuple((model.get("provider"), model.get("model")) for model in (res.get("models") or []))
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
