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


def socket_path():
    return os.path.join(runtime_dir(), 'aime', 'api.sock')


def session_token():
    try:
        with open(os.path.join(runtime_dir(), 'aime', 'api-token'), encoding='utf-8') as fh:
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


def request_json(method, url, body=None, headers=None, timeout=5):
    data = None if body is None else json.dumps(body).encode()
    hdrs = auth_headers(headers)
    sock = socket_path()
    if os.path.exists(sock):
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
            raise urllib.error.HTTPError(url, resp.status, resp.reason, hdrs, None)
        return json.loads(raw or b'null')
    req = urllib.request.Request(url, method=method, data=data, headers=hdrs)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read() or b'null')
