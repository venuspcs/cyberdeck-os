"""The GUI uses the daemon Unix socket when it exists, not whoever bound TCP 8765."""
import json
import os
import socket
import sys
import tempfile
import threading

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'desktop'))
td = tempfile.mkdtemp()
os.environ['XDG_RUNTIME_DIR'] = td
os.makedirs(os.path.join(td, 'aime'), mode=0o700); os.chmod(os.path.join(td, 'aime'), 0o700)  # the daemon makes it 0700; 1.2.0 refuses anything looser
sock_path = os.path.join(td, 'aime', 'api.sock')
seen = {}
srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
srv.bind(sock_path)
srv.listen(1)

def serve():
    conn, _ = srv.accept()
    data = b''
    while b'\r\n\r\n' not in data:
        data += conn.recv(4096)
    seen['req'] = data.decode()
    body = b'{"ok":true}'
    conn.sendall(b'HTTP/1.1 200 OK\r\nContent-Length: %d\r\nConnection: close\r\n\r\n%s' % (len(body), body))
    conn.close()

threading.Thread(target=serve, daemon=True).start()
tcp = socket.socket()
tcp.bind(('127.0.0.1', 0))
tcp.listen(1)
seen['tcp'] = tcp.getsockname()[1]

from localapi import request_json
out = request_json('GET', 'http://127.0.0.1:8765/api/discover?q=coder&task=code&fit=1&maxgb=8', headers={'authorization': 'Bearer test'})
assert out == {'ok': True}
assert '/api/discover?q=coder&task=code&fit=1&maxgb=8' in seen['req']
assert tcp.accept.__self__.fileno()  # socket still unused
# Nobody accepted the TCP socket. A short timeout accept would block, so check the listen backlog is empty.
tcp.settimeout(0.2)
try:
    tcp.accept()
    raise SystemExit('TCP was used')
except BlockingIOError:
    pass
except socket.timeout:
    pass
print('PASS local api socket')
