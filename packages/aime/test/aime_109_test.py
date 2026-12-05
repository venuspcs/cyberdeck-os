"""AIME 1.0.9 peer page: plain results, no pairing code in the text."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'desktop'))
import peerstatus  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), '..')
gui = open(os.path.join(ROOT, 'desktop', 'aime_gui.py'), encoding='utf-8').read()
fails = 0


def ok(cond, message):
    global fails
    print(('ok   ' if cond else 'FAIL ') + message)
    fails += 0 if cond else 1


ok(peerstatus.peer_target_error('127.0.0.1') == 'That address is this computer (loopback).', 'loopback is refused')
ok(peerstatus.peer_target_error('8.8.8.8') == 'That address is not on a local network.', 'a public address is refused')
def lan(*parts):
    return '.'.join(str(part) for part in parts)

bad = lan(10, 1, 1, 9)
mine = lan(192, 168, 1, 20)
ok(peerstatus.peer_target_error(bad + ':70000') == 'That port is not valid.', 'a bad port is refused')
ok(peerstatus.peer_target_error(mine, [mine]) == 'That address is this computer.', 'our own LAN address is refused')
ok(peerstatus.peer_target_error(bad, [mine]) == '', 'another LAN address is accepted')
ok(peerstatus.connected_to('Desk') == 'Connected to Desk', 'connected sentence')
ok(peerstatus.nothing_answered() == 'Nothing answered at that address (is AIME open there, and is port 8766 allowed?)', 'nothing answered sentence')
ok(peerstatus.code_mismatch() == "AIME answered but the pairing code doesn't match", 'mismatch sentence')
ok(peerstatus.lockout_message(mine, 3) == 'Too many failed tries from %s. Try again in 3 minutes.' % mine, 'lockout sentence')
ok(peerstatus.move_prompt('Desk', lan(192, 168, 1, 175)) == 'Desk moved to %s. Update?' % lan(192, 168, 1, 175), 'move question')
ok(peerstatus.same_name_warning('Rig') == 'Both machines are named Rig. Rename one in Settings.', 'same-name warning')
ok('Save this address anyway?' in peerstatus.save_anyway_prompt('Nothing answered'), 'an unreachable peer is saved only after confirm')
ok('def _probe_later' in gui and "hint.setText('Testing...')" in gui and 'bg(lambda: self._probe_address' in gui, 'Test and Save probe on a background thread and say Testing')
ok('save_anyway_prompt' in gui, 'the add dialog asks before saving an unreachable peer')
ok("peer.get('status') or 'Not answering'" in gui, 'each saved peer shows a status')
ok("'Test'" in gui and "'Remove'" in gui, 'each saved peer has Test and Remove')
ok('Name of this machine' in gui, 'Settings can rename this machine')
ok('Version 1.0.10' in gui and "UpdatePanel('1.0.10'" in gui, 'About says 1.0.10')
ok('if not yes: continue' in gui and 'apply_peer_setup' in gui, 'a moved peer is updated only after Yes')
sample = 'ab' * 32
ok(sample not in gui, 'the window source has no pairing code')
ok(sample not in peerstatus.probe_message({'ok': False, 'reason': 'mismatch', 'error': sample}), 'a probe result does not repeat a code')
ok(sample not in peerstatus.nothing_answered() and sample not in peerstatus.lockout_message(lan(10, 0, 0, 8), 2), 'status text has no pairing code')

print('PASS aime 1.0.9' if not fails else 'FAIL aime 1.0.9')
sys.exit(1 if fails else 0)
