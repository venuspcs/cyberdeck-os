"""How Eyes and Hands is turned on. The talk key stays Meta+Space."""
DEFAULT_HOTKEY = 'Meta+E'
DEFAULT_PHRASE = 'activate eyes'
RESERVED_TALK = 'Meta+Space'


def norm_hotkey(seq):
    return ''.join(str(seq or '').split()).lower()


def accept_eyes_hotkey(seq, talk):
    """A usable eyes hotkey, or '' when it clashes with the voice key."""
    text = str(seq or '').strip()
    if not text:
        return ''
    folded = norm_hotkey(text)
    if folded == norm_hotkey(RESERVED_TALK):
        return ''
    if talk and folded == norm_hotkey(talk):
        return ''
    return text


def is_eyes_phrase(text, phrase=DEFAULT_PHRASE):
    got = str(text or '').strip().strip('.!?').lower()
    want = str(phrase or DEFAULT_PHRASE).strip().lower()
    return bool(want) and got == want
