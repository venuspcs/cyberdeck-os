"""AIME 2.8.6 GUI: team file edits, share checkbox, bot image button, weekly security switch."""
import os, sys
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'desktop'))
from PyQt6.QtWidgets import QApplication, QWidget, QMessageBox, QPushButton
app = QApplication.instance() or QApplication([])
import botspage, extraspage

class Main(QWidget):
    def __init__(self): super().__init__(); self.calls = []; self.cbs = {}
    def run_bg_http(self, m, p, b, t, cb): self.calls.append((m, p, b)); self.cbs[p.split('?')[0]] = cb
    def goto(self, k): pass
    def __getattr__(self, k): return lambda *a, **k: None

mn = Main(); bp = botspage.BotsPage(mn, lambda *a: None)
assert bp.team_edit.text().startswith('Workers may propose') and bp.team_share.text().startswith('Share the work')
bp.team_edit.setChecked(True); bp.team_share.setChecked(True)
labels = [b.text() for b in bp.findChildren(QPushButton)]
for want in ('Show diff', 'Approve edit', 'Reject', 'Undo last approved', 'Make an image for this (uses the image add-ons)'): assert want in labels, want
bp.load_edits(); assert mn.calls[-1][:2] == ('GET', '/api/team/edits')
mn.cbs['/api/team/edits']({'edits': [{'id': 'e1', 'path': 'notes.txt', 'status': 'pending', 'isNew': False, 'root': '/p', 'diff': ' one\n-two\n+TWO'}]}, None)
assert bp.edit_pick.count() == 1 and 'notes.txt' in bp.edit_pick.itemText(0)
bp.edit_action('show'); assert '-two' in bp.edit_diff.toPlainText() and '+TWO' in bp.edit_diff.toPlainText()
botspage.QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)
bp.edit_action('approve'); assert mn.calls[-1] == ('POST', '/api/team/edits', {'action': 'approve', 'id': 'e1'})
bp.edit_action('undo'); assert mn.calls[-1] == ('POST', '/api/team/edits', {'action': 'undo', 'id': ''})
bp.load_shared(); mn.cbs['/api/team/shared']({'tasks': [], 'peers': ['Rig']}, None); assert 'Rig' in bp.shared_lbl.text()
# bot image button
name = next(iter(bp.inputs)); bp.inputs[name].setText('draw a flyer for my post')
bp.bot_image(name, bp.outputs[name]); c = mn.calls[-1]; assert c[1] == '/api/bots/image' and c[2]['input'] == 'draw a flyer for my post', c
print('aime_286 team/bot gui ok')
x = extraspage.ExtrasBox(mn)
assert 'Weekly security check' in x.weekly.text()
x.weekly_toggle(True); assert mn.calls[-1] == ('POST', '/api/security/schedule', {'enabled': True})
mn.cbs['/api/security/schedule']({'enabled': True, 'lastRun': 0, 'nextRun': 0, 'changes': [{'text': 'New device on your network: 198.51.100.9'}]}, None)
assert x.weekly.isChecked() and 'New device' in x.weekly_lbl.text()
x.weekly_now(); assert mn.calls[-1] == ('POST', '/api/security/schedule', {'runNow': True})
print('aime_286 weekly gui ok')
