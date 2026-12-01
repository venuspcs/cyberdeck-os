"""KWin shortcut scripts. One callback per script: KWin keeps a single callback for every shortcut a script registers,
so a second registerShortcut (the text box) was the callback both keys actually ran."""
SERVICE = 'io.github.venuspcs.AIME'
PATH = '/Voice'
LEGACY_SCRIPT = 'aime-hotkeys'
TALK_TITLE = 'AIME: talk'
TYPE_TITLE = 'AIME: type to AIME'


def script_body(title, seq, method):
    return f'registerShortcut({title!r}, {title!r}, {seq!r}, function () {{ callDBus({SERVICE!r}, {PATH!r}, "", {method!r}); }});\n'


def shortcut_scripts(talk_seq, text_seq):
    """(script name, javascript) pairs. Empty when that key is unset."""
    out = []
    if talk_seq:
        out.append(('aime-hotkey-talk', script_body(TALK_TITLE, talk_seq, 'toggleListen')))
    if text_seq:
        out.append(('aime-hotkey-type', script_body(TYPE_TITLE, text_seq, 'showTextBox')))
    return out
