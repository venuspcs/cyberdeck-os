#!/usr/bin/python3
"""Password check for the Nomad gate.

nginx workers run as www-data. pam_unix will not check another user's
password unless the caller is root or in the shadow group, and that group
can read every password hash. This helper stays root and checks the
browser's HTTP Basic credentials. nginx then adds X-Cyberdeck-Email and
X-Cyberdeck-Name for Open WebUI.

The browser password dialog is unchanged. A separate login page was tried
and removed: the repeated prompts on one machine happened while Open WebUI
was still starting, not because of that dialog.
"""
from __future__ import annotations

import base64
import binascii
import ctypes
import os
import pwd
import re
import socket
import socketserver
import struct
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler

SOCK_PATH = os.environ.get('CYBERDECK_GATE_SOCK', '/run/cyberdeck-nomad-gate/auth.sock')
LOG_PATH = os.environ.get('CYBERDECK_GATE_LOG', '/var/log/cyberdeck-nomad-gate.log')
PAM_SERVICE = 'cyberdeck-nomad'

GATE_ON = (
    'WEBUI_AUTH=true',
    'ENABLE_SIGNUP=false',
    'DEFAULT_USER_ROLE=pending',
    'WEBUI_AUTH_TRUSTED_EMAIL_HEADER=X-Cyberdeck-Email',
    'WEBUI_AUTH_TRUSTED_NAME_HEADER=X-Cyberdeck-Name',
)
# Direct access to port 3000 is rejected by the firewall except for root
# and www-data. Turning the gate off drops the trusted-header requirement
# so that remaining path can use Open WebUI's own login.
GATE_OFF_DROP = (
    'ENABLE_SIGNUP=false',
    'DEFAULT_USER_ROLE=pending',
    'WEBUI_AUTH_TRUSTED_EMAIL_HEADER=X-Cyberdeck-Email',
    'WEBUI_AUTH_TRUSTED_NAME_HEADER=X-Cyberdeck-Name',
)

USER_RE = re.compile(r'^[A-Za-z_][A-Za-z0-9_.-]{0,31}$')
PAM_SUCCESS = 0
PAM_PROMPT_ECHO_OFF = 1
PAM_ERROR_MSG = 3
PAM_TEXT_INFO = 4
PAM_RHOST = 4
PAM_DISALLOW_NULL_AUTHTOK = 0x1
PAM_BUF_ERR = 5
PAM_CONV_ERR = 19


def user_ok(name):
    return bool(name) and bool(USER_RE.fullmatch(name))


def basic_credentials(header):
    """Return (user, password) from an HTTP Basic header, or ('', '')."""
    if not header:
        return '', ''
    scheme, _, rest = header.partition(' ')
    if scheme.lower() != 'basic' or not rest.strip():
        return '', ''
    try:
        raw = base64.b64decode(rest.strip(), validate=True)
        text = raw.decode('utf-8')
    except (binascii.Error, ValueError, UnicodeError):
        return '', ''
    user, sep, password = text.partition(':')
    if not sep:
        return '', ''
    return user, password


def client_addr(value):
    value = (value or '').strip()
    if value and re.fullmatch(r'[0-9A-Fa-f:.]+', value) and len(value) <= 64:
        return value
    return '-'


def _service_span(lines, name):
    start = None
    for i, line in enumerate(lines):
        if line.startswith(f'  {name}:'):
            start = i
            break
    if start is None:
        return None
    end = len(lines)
    for j in range(start + 1, len(lines)):
        line = lines[j]
        if line.startswith('  ') and not line.startswith('   ') and line.rstrip('\n').endswith(':'):
            end = j
            break
    return start, end


def set_webui_gate(text, enabled):
    """Turn trusted-header login on or off inside the open-webui service only."""
    lines = text.splitlines(keepends=True)
    span = _service_span(lines, 'open-webui')
    if span is None:
        return text
    start, end = span
    block = ''.join(lines[start:end])
    if enabled:
        if 'environment:' not in block:
            return text
        for item in GATE_ON:
            if item in block:
                continue
            block = block.replace('    environment:\n', '    environment:\n      - ' + item + '\n', 1)
    else:
        kept = []
        for line in block.splitlines(keepends=True):
            if any(item in line for item in GATE_OFF_DROP):
                continue
            kept.append(line)
        block = ''.join(kept)
        if 'WEBUI_AUTH=true' not in block and 'environment:' in block:
            block = block.replace('    environment:\n', '    environment:\n      - WEBUI_AUTH=true\n', 1)
    return ''.join(lines[:start]) + block + ''.join(lines[end:])


def _pam_authenticate(user, password, rhost):
    lib = ctypes.CDLL('libpam.so.0')
    libc = ctypes.CDLL('libc.so.6')

    class PamMessage(ctypes.Structure):
        _fields_ = [('msg_style', ctypes.c_int), ('msg', ctypes.c_char_p)]

    class PamResponse(ctypes.Structure):
        _fields_ = [('resp', ctypes.c_char_p), ('resp_retcode', ctypes.c_int)]

    conv_fn = ctypes.CFUNCTYPE(
        ctypes.c_int,
        ctypes.c_int,
        ctypes.POINTER(ctypes.POINTER(PamMessage)),
        ctypes.POINTER(ctypes.POINTER(PamResponse)),
        ctypes.c_void_p,
    )

    class PamConv(ctypes.Structure):
        _fields_ = [('conv', conv_fn), ('appdata_ptr', ctypes.c_void_p)]

    libc.calloc.argtypes = [ctypes.c_size_t, ctypes.c_size_t]
    libc.calloc.restype = ctypes.c_void_p
    libc.strdup.argtypes = [ctypes.c_char_p]
    libc.strdup.restype = ctypes.c_void_p
    libc.free.argtypes = [ctypes.c_void_p]
    secret = password.encode()

    @conv_fn
    def conv(num_msg, msg, resp, _app):
        if num_msg <= 0 or num_msg > 8:
            return PAM_CONV_ERR
        buf = libc.calloc(num_msg, ctypes.sizeof(PamResponse))
        if not buf:
            return PAM_BUF_ERR
        arr = ctypes.cast(buf, ctypes.POINTER(PamResponse))
        for i in range(num_msg):
            style = msg[i].contents.msg_style
            if style == PAM_PROMPT_ECHO_OFF:
                arr[i].resp = ctypes.cast(libc.strdup(secret), ctypes.c_char_p)
                arr[i].resp_retcode = 0
            elif style in (PAM_ERROR_MSG, PAM_TEXT_INFO):
                arr[i].resp = None
                arr[i].resp_retcode = 0
            else:
                libc.free(buf)
                return PAM_CONV_ERR
        resp[0] = ctypes.cast(buf, ctypes.POINTER(PamResponse))
        return PAM_SUCCESS

    lib.pam_start.argtypes = [
        ctypes.c_char_p, ctypes.c_char_p, ctypes.POINTER(PamConv), ctypes.POINTER(ctypes.c_void_p)
    ]
    lib.pam_start.restype = ctypes.c_int
    lib.pam_set_item.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
    lib.pam_set_item.restype = ctypes.c_int
    lib.pam_authenticate.argtypes = [ctypes.c_void_p, ctypes.c_int]
    lib.pam_authenticate.restype = ctypes.c_int
    lib.pam_acct_mgmt.argtypes = [ctypes.c_void_p, ctypes.c_int]
    lib.pam_acct_mgmt.restype = ctypes.c_int
    lib.pam_end.argtypes = [ctypes.c_void_p, ctypes.c_int]
    lib.pam_end.restype = ctypes.c_int

    holder = PamConv(conv, None)
    pamh = ctypes.c_void_p()
    rc = lib.pam_start(PAM_SERVICE.encode(), user.encode(), ctypes.byref(holder), ctypes.byref(pamh))
    if rc != PAM_SUCCESS:
        return False
    try:
        if rhost and rhost != '-':
            host = ctypes.create_string_buffer(rhost.encode())
            lib.pam_set_item(pamh, PAM_RHOST, ctypes.cast(host, ctypes.c_void_p))
        rc = lib.pam_authenticate(pamh, PAM_DISALLOW_NULL_AUTHTOK)
        if rc == PAM_SUCCESS:
            rc = lib.pam_acct_mgmt(pamh, 0)
        return rc == PAM_SUCCESS
    finally:
        lib.pam_end(pamh, rc)


def authenticate(user, password, rhost=''):
    if not user_ok(user) or not password or '\x00' in password or len(password) > 1024:
        return False
    try:
        return _pam_authenticate(user, password, rhost)
    except OSError:
        return False


def log_failure(user, rhost):
    shown = user if user_ok(user) else '-'
    line = f"PAM: user '{shown}' - not authenticated: Authentication failure, client: {client_addr(rhost)}\n"
    try:
        fd = os.open(LOG_PATH, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o640)
        try:
            os.write(fd, line.encode())
        finally:
            os.close(fd)
    except OSError:
        pass


def peer_allowed(conn):
    try:
        raw = conn.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize('3i'))
        _pid, uid, _gid = struct.unpack('3i', raw)
    except OSError:
        return False
    if uid == 0 or uid == os.geteuid():
        return True
    try:
        return uid == pwd.getpwnam('www-data').pw_uid
    except KeyError:
        return False


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.0'
    server_version = 'cyberdeck-gate'

    def handle(self):
        if not peer_allowed(self.connection):
            self.close_connection = True
            return
        super().handle()

    def log_message(self, fmt, *args):
        return

    def _send(self, code, headers=None):
        self.send_response(code)
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.send_header('Content-Length', '0')
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()

    def _check(self):
        user, password = basic_credentials(self.headers.get('Authorization'))
        rhost = client_addr(self.headers.get('X-Cyberdeck-Client'))
        if user_ok(user) and authenticate(user, password, rhost):
            self._send(200, {'X-Cyberdeck-User': user})
            return
        if user or password:
            log_failure(user, rhost)
        self._send(401)

    def do_GET(self):
        if urllib.parse.urlsplit(self.path).path == '/check':
            self._check()
            return
        self._send(404)

    def do_POST(self):
        self.do_GET()


class Server(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True
    request_queue_size = 16

    def __init__(self, path):
        if os.path.exists(path):
            os.unlink(path)
        super().__init__(path, Handler)


def serve():
    os.makedirs(os.path.dirname(SOCK_PATH), mode=0o755, exist_ok=True)
    server = Server(SOCK_PATH)
    os.chmod(SOCK_PATH, 0o660)
    try:
        www = pwd.getpwnam('www-data')
        os.chown(SOCK_PATH, 0, www.pw_gid)
    except (KeyError, PermissionError):
        pass
    try:
        server.serve_forever()
    finally:
        server.server_close()
        if os.path.exists(SOCK_PATH):
            os.unlink(SOCK_PATH)


def main(argv):
    if len(argv) >= 2 and argv[1] == '--webui-mode':
        if len(argv) != 4 or argv[2] not in ('on', 'off'):
            print('usage: nomad-gate-auth --webui-mode on|off COMPOSE', file=sys.stderr)
            return 2
        path = argv[3]
        with open(path) as fh:
            text = fh.read()
        new = set_webui_gate(text, argv[2] == 'on')
        if new != text:
            with open(path, 'w') as fh:
                fh.write(new)
        return 0
    serve()
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
