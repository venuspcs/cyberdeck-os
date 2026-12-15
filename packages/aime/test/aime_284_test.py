"""AIME 2.8.4 GUI: bot progress view with Cancel, Team box, Ask AIME focus."""
import os, sys
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'desktop'))
from PyQt6.QtWidgets import QApplication, QWidget
app = QApplication.instance() or QApplication([])
import botspage

class Main(QWidget):
    def __init__(self): super().__init__(); self.calls = []; self.cbs = {}
    def run_bg_http(self, m, p, b, t, cb):
        self.calls.append((m, p, b, t)); self.cbs[p] = cb
        if p == '/api/bots': cb({'bots': [], 'models': []}, None)
    def goto(self, k): pass

mn = Main(); bp = botspage.BotsPage(mn, lambda u: None)
assert set(bp.views) == botspage.WEB_BOTS
# Scam Hunter: starts a run with an id and a long timeout, shows a status and Cancel
bp.inputs['Scam Hunter'].setText('x.com/someone'); bp.run_bot('Scam Hunter', '')
m, p, b, t = mn.calls[-1]; assert (m, p) == ('POST', '/api/bots/run') and b['bot'] == 'Scam Hunter' and b['runId'] and t >= 900
v = bp.views['Scam Hunter']; assert v.busy and not v.isHidden() and v.cancel_btn.isEnabled() and 'Checking the web' in v.status.text() and 'elapsed' in v.status.text()
assert not v.start('/api/bots/run', {'bot': 'Scam Hunter'}, 'again'), 'one run at a time per bot'
# a poll shows the live step and the steps so far
v.tick(); m, p, b, t = mn.calls[-1]; assert m == 'GET' and p == '/api/bots/progress?id=' + v.rid
mn.cbs[p]({'state': 'running', 'step': 'Asking the model (qwen3:8b), this can take a few minutes…', 'steps': [{'at': 0, 'text': 'Starting…'}, {'at': 4000, 'text': 'Fetching the X profile…'}, {'at': 9000, 'text': 'Asking the model (qwen3:8b), this can take a few minutes…'}]}, None)
assert 'Asking the model' in v.status.text(); assert '0:04  Fetching the X profile' in v.out.toPlainText()
# a stale poll from an older run is ignored
v.progress('old', {'step': 'WRONG'}, None); assert 'WRONG' not in v.status.text()
# Cancel
v.cancel(); m, p, b, t = mn.calls[-1]; assert (m, p, b['id']) == ('POST', '/api/bots/cancel', v.rid) and not v.cancel_btn.isEnabled()
mn.cbs['/api/bots/run']({'answer': 'Cancelled. Nothing more was fetched or asked.', 'cancelled': True}, None)
assert not v.busy and 'Cancelled after' in v.status.text() and v.cancel_btn.isHidden() and 'Cancelled' in v.out.toPlainText()
# a normal finish
bp.inputs['Crypto Watch'].setText('eth'); bp.run_bot('Crypto Watch', ''); v2 = bp.views['Crypto Watch']
mn.cbs['/api/bots/run']({'answer': 'Ethereum is up.', 'sources': [{'title': 'CoinGecko', 'where': 'https://www.coingecko.com'}], 'model': 'qwen3:8b'}, None)
assert 'Done in' in v2.status.text() and 'Ethereum is up' in v2.out.toPlainText()
# an error
bp.run_bot('Local News', ''); v3 = bp.views['Local News']; mn.cbs['/api/bots/run'](None, 'HTTP 502'); assert 'Failed after' in v3.status.text()
# Team
bp.run_team(); assert 'Type a task' in bp.team_out.toPlainText()
bp.team_task.setPlainText('Plan a 72-hour kit'); bp.team_web.setChecked(True); bp.run_team()
m, p, b, t = mn.calls[-1]; assert (m, p) == ('POST', '/api/team/run') and b['task'] == 'Plan a 72-hour kit' and b['web'] is True and b['runId']
mn.cbs['/api/team/run']({'answer': 'Get water.', 'plan': ['Water', 'Food'], 'review': 'none', 'model': 'qwen3:8b'}, None)
txt = bp.team_out.toPlainText(); assert 'Get water.' in txt and 'Water' in txt and 'Reviewer notes' in txt and 'Done in' in bp.team_view.status.text()
assert botspage.fmt_secs(125) == '2:05'
# Ask AIME
src = open(os.path.join(HERE, '..', 'desktop', 'aime_gui.py')).read()
assert "def ask_focus" in src and "b'ask' if '--ask' in sys.argv" in src and "w.ask_focus" in src
print('aime_284 gui ok')
