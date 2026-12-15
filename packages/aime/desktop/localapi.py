"""Talk to the AIME daemon. Prefer its Unix socket so a process that binds TCP 8765 is ignored."""
from __future__ import annotations
import json
import os
import socket
import urllib.request
from http.client import HTTPConnection
from urllib.parse import urlsplit


def runtime_dir():
    return os.environ.get('XDG_RUNTIME_DIR') or os.path.join('/tmp', 'aime-runtime-%s' % os.getuid())


def own_dir(path):
    """True for a real directory (not a link) owned by this user. The /tmp fallback name is one any user can create first."""
    try:
        st = os.lstat(path)
    except OSError:
        return False
    import stat
    return stat.S_ISDIR(st.st_mode) and st.st_uid == os.getuid() and (st.st_mode & 0o077) == 0


def trusted_runtime():
    """The aime folder under the runtime dir, or '' when it is missing or belongs to someone else."""
    base = runtime_dir()
    folder = os.path.join(base, 'aime')
    if not os.environ.get('XDG_RUNTIME_DIR') and not own_dir(base):
        return ''
    return folder if own_dir(folder) else ''


def socket_path():
    folder = trusted_runtime()
    return os.path.join(folder, 'api.sock') if folder else ''


def session_token():
    folder = trusted_runtime()
    if not folder:
        return ''
    try:
        with open(os.path.join(folder, 'api-token'), encoding='utf-8') as fh:
            return fh.read().strip()
    except OSError:
        return ''


def auth_headers(headers=None):
    """Bearer session token for the local API. External downloads must not use this."""
    hdrs = dict(headers or {})
    if not any(k.lower() == 'authorization' for k in hdrs):
        tok = session_token()
        if tok:
            hdrs['authorization'] = 'Bearer ' + tok
    return hdrs


class UnixHTTPConnection(HTTPConnection):
    def __init__(self, path):
        super().__init__('localhost')
        self._unix = path

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self._unix)


def error_message(status, reason, raw):
    """The server's JSON error, when it sent one. Otherwise the HTTP status line."""
    text = raw.decode('utf-8', 'replace') if isinstance(raw, (bytes, bytearray)) else str(raw or '')
    try:
        msg = json.loads(text).get('error')
    except (ValueError, AttributeError):
        msg = ''
    if msg:
        return str(msg)
    return text.strip() or ('HTTP Error %s: %s' % (status, reason))


class ApiError(urllib.error.HTTPError):
    def __init__(self, url, status, reason, message):
        super().__init__(url, status, reason, {}, None)
        self.aime_message = message or ('HTTP Error %s: %s' % (status, reason))

    def __str__(self):
        return self.aime_message


def request_json(method, url, body=None, headers=None, timeout=5):
    data = None if body is None else json.dumps(body).encode()
    hdrs = auth_headers(headers)
    sock = socket_path()
    if sock and os.path.exists(sock):
        parts = urlsplit(url)
        conn = UnixHTTPConnection(sock)
        conn.timeout = timeout
        target = parts.path or '/'
        if parts.query:
            target += '?' + parts.query
        conn.request(method, target, data, hdrs)
        resp = conn.getresponse()
        raw = resp.read()
        if resp.status >= 400:
            raise ApiError(url, resp.status, resp.reason, error_message(resp.status, resp.reason, raw))
        return json.loads(raw or b'null')
    req = urllib.request.Request(url, method=method, data=data, headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read() or b'null')
    except urllib.error.HTTPError as err:
        raw = err.read() if err.fp else b''
        raise ApiError(url, err.code, err.reason, error_message(err.code, err.reason, raw)) from None
