"""Local wall-clock stamps. The zone is this machine's zone, not UTC."""
from __future__ import annotations

import time


def format_local(when=None):
    if when is None:
        when = time.time()
    else:
        when = float(when)
        if when > 1e12:
            when = when / 1000.0
    lt = time.localtime(when)
    zone = time.strftime('%Z', lt) or time.strftime('%z', lt) or 'local'
    return time.strftime('%Y-%m-%d %H:%M:%S ', lt) + zone


def format_duration(start_ms, end_ms=None, now_ms=None):
    try:
        start = int(start_ms)
    except (TypeError, ValueError):
        return ''
    if start <= 0:
        return ''
    if end_ms:
        end = int(end_ms)
    else:
        end = int(now_ms if now_ms is not None else time.time() * 1000)
    secs = max(0, int(round((end - start) / 1000)))
    h, rem = divmod(secs, 3600)
    m, s = divmod(rem, 60)
    if h:
        return '%dh %dm %ds' % (h, m, s)
    if m:
        return '%dm %ds' % (m, s)
    return '%ds' % s


def localize_log_text(text):
    """Rewrite trailing-Z timestamps in a log into this machine's zone."""
    import re
    from datetime import datetime

    def repl(match):
        raw = match.group(0).replace('Z', '+00:00')
        try:
            dt = datetime.fromisoformat(raw).astimezone()
        except ValueError:
            return match.group(0)
        return format_local(dt.timestamp())

    return re.sub(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z', repl, str(text or ''))
