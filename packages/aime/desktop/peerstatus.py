"""Plain sentences for the Peers page. No pairing code is included."""

STATUS_CONNECTED = 'Connected'
STATUS_DOWN = 'Not answering'
STATUS_MISMATCH = 'Code mismatch'
STATUS_LOCKED = 'Locked out'


def connected_to(name):
    return 'Connected to %s' % (name or 'the other machine')


def nothing_answered():
    return 'Nothing answered at that address (is AIME open there, and is port 8766 allowed?)'


def code_mismatch():
    return "AIME answered but the pairing code doesn't match"


def lockout_message(ip, minutes):
    return 'Too many failed tries from %s. Try again in %s minutes.' % (ip, max(1, int(minutes)))


def move_prompt(name, ip):
    return '%s moved to %s. Update?' % (name, ip)


def same_name_warning(name):
    return 'Both machines are named %s. Rename one in Settings.' % name


def probe_message(res):
    if not isinstance(res, dict):
        return nothing_answered()
    if res.get('message'):
        return str(res.get('message'))
    if res.get('ok'):
        return connected_to(res.get('name'))
    if res.get('reason') == 'mismatch':
        return code_mismatch()
    if res.get('error'):
        return str(res.get('error'))
    return nothing_answered()


def _ip_int(ip):
    parts = str(ip or '').split('.')
    if len(parts) != 4:
        return None
    nums = []
    for part in parts:
        if not part.isdigit():
            return None
        num = int(part)
        if num > 255:
            return None
        nums.append(num)
    return (nums[0] << 24) | (nums[1] << 16) | (nums[2] << 8) | nums[3]


def _private(ip):
    value = _ip_int(ip)
    if value is None:
        return False
    for base, bits in ((0x0a000000, 8), (0xac100000, 12), (0xc0a80000, 16), (0xa9fe0000, 16)):
        mask = (0xffffffff << (32 - bits)) & 0xffffffff
        if (value & mask) == (base & mask):
            return True
    return False


def peer_target_error(text, own_ips=()):
    """Refuse loopback, this computer's LAN addresses, public addresses, and bad ports."""
    raw = str(text or '').strip()
    if not raw:
        return 'Enter an address.'
    body = raw.split('://', 1)[1] if '://' in raw else raw
    body = body.split('/')[0]
    if body.startswith('['):
        host = body[1:].split(']', 1)[0].lower()
        return 'That address is this computer (loopback).' if host == '::1' else 'That address is not on a local network.'
    host, sep, port = body.partition(':')
    host = host.lower()
    if sep:
        if not port.isdigit() or not 1 <= int(port) <= 65535:
            return 'That port is not valid.'
    if host in ('localhost', '127.0.0.1', '::1'):
        return 'That address is this computer (loopback).'
    if _ip_int(host) is None or not _private(host):
        return 'That address is not on a local network.'
    if host in {str(ip) for ip in (own_ips or ())}:
        return 'That address is this computer.'
    return ''


def address_rejected(text):
    low = str(text or '').lower()
    return (
        'this computer' in low
        or 'local network' in low
        or 'port is not valid' in low
        or 'not valid' in low
        or 'pairing code' in low
        or low.startswith('enter an address')
        or 'enter the pairing code' in low
    )


def save_anyway_prompt(message):
    return (message or nothing_answered()) + '\n\nSave this address anyway?'
