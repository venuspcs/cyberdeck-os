"""AIME 2.8.5 fix1 GUI: multi-select download with total size, per-add-on queue progress, Cancel."""
import os, sys
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'desktop'))
from PyQt6.QtWidgets import QApplication, QWidget, QMessageBox, QAbstractItemView
from PyQt6.QtCore import QItemSelectionModel
app = QApplication.instance() or QApplication([])
import extraspage

class Main(QWidget):
    def __init__(self): super().__init__(); self.calls = []; self.cbs = {}
    def run_bg_http(self, m, p, b, t, cb): self.calls.append((m, p, b)); self.cbs[p.split('?')[0]] = cb
    def goto(self, k): pass

mn = Main(); x = extraspage.ExtrasBox(mn)
assert x.table.selectionMode() == QAbstractItemView.SelectionMode.ExtendedSelection
ADD = {'folder': '/media/x/AIME/Addons', 'free': 50e9, 'addons': [
    {'id': 'kiwix-tools', 'name': 'ZIM full-text search tool', 'size': 2.02e7, 'installed': False, 'unavailable': '', 'job': None},
    {'id': 'pmtiles', 'name': 'Offline map cutter', 'size': 1.74e7, 'installed': False, 'unavailable': '', 'job': {'got': 0, 'total': 0, 'done': False, 'error': '', 'queued': True}},
    {'id': 'map-viewer', 'name': 'Map viewer', 'size': 9.2e5, 'installed': False, 'unavailable': '', 'job': None}]}
x.show_addons(ADD, None); assert x.table.item(1, 2).text() == 'Waiting in line…' and x.table.item(2, 1).text() == '920 KB'
def pick(*rows):
    x.table.clearSelection(); sm = x.table.selectionModel()
    for r in rows: sm.select(x.table.model().index(r, 0), QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows)
msgs = []
class Box:
    Icon = QMessageBox.Icon; StandardButton = QMessageBox.StandardButton
    def __init__(self, *a): msgs.append(a[2]); self.d = None
    def setDefaultButton(self, b): self.d = b
    def exec(self): return QMessageBox.StandardButton.Yes
extraspage.QMessageBox = Box
# select all three and press Download: no "pick first" error; plan is asked, total shown
pick(0, 1, 2); assert len(x.selected()) == 3
x.download(False); assert mn.calls[-1] == ('POST', '/api/addons/plan', {'ids': ['kiwix-tools', 'pmtiles', 'map-viewer']})
mn.cbs['/api/addons/plan']({'items': [{'id': a['id'], 'name': a['name'], 'size': a['size']} for a in ADD['addons']], 'total': 3.852e7, 'free': 50e9, 'tooBig': False}, None)
assert msgs and 'Total: 38.5 MB' in msgs[-1] and 'ZIM full-text' in msgs[-1], msgs
assert mn.calls[-1] == ('POST', '/api/addons/download-many', {'ids': ['kiwix-tools', 'pmtiles', 'map-viewer'], 'force': False})
# selection survives a live refresh
x.show_addons(ADD, None); assert len(x.selected()) == 3, x.selected_rows()
# too big on the total
pick(0, 2); x.download(False); mn.cbs['/api/addons/plan']({'items': [{'id': 'kiwix-tools', 'name': 'k', 'size': 1}, {'id': 'map-viewer', 'name': 'm', 'size': 1}], 'total': 9e11, 'free': 1e9, 'tooBig': True}, None)
assert 'Too big' in msgs[-1] and 'in total' in msgs[-1]; assert mn.calls[-1][1] == '/api/addons/download-many' and mn.calls[-1][2]['force'] is True
# Cancel with several picked cancels each; with none picked cancels all
pick(0, 1); x.cancel(); assert [c for c in mn.calls if c[1] == '/api/addons/cancel'][-2:] == [('POST', '/api/addons/cancel', {'id': 'kiwix-tools'}), ('POST', '/api/addons/cancel', {'id': 'pmtiles'})]
x.table.clearSelection(); x.cancel(); assert mn.calls[-1] == ('POST', '/api/addons/cancel', {'all': True})
# single still works
pick(0); extraspage.QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes); x.download(False); assert mn.calls[-1] == ('POST', '/api/addons/download', {'id': 'kiwix-tools', 'force': False})
print('aime_285 fix1 gui ok')
# map/image result: plain-text log must not crash when the download finishes
x.load_maps(); mn.cbs['/api/maps']({'port': 8765, 'regions': [{'id': 'baldwin-al', 'name': 'Baldwin County, Alabama', 'maxzoom': 15}], 'maps': []}, None); x.map_get(False)
mn.cbs['/api/maps/extract']({'done': True, 'name': 'baldwin-al', 'bytes': 28269445}, None)
assert 'Done in' in x.map_view.status.text() and 'Map saved: baldwin-al' in x.map_out.toPlainText(), (x.map_view.status.text(), x.map_out.toPlainText())
x.iprompt.setText('barn'); x.make_image(); mn.cbs['/api/image/make']({'file': '/nonexistent/x.png'}, None)
assert 'Saved to /nonexistent/x.png' in x.iout.toPlainText()
# Open map asks the server again, so a finished map is found even if the list was not refreshed
opened = []; extraspage.open_web = lambda parent, title, url: opened.append(url)
x.maps.clear(); x.open_map(); assert mn.calls[-1][:2] == ('GET', '/api/maps')
mn.cbs['/api/maps']({'port': 8765, 'regions': [], 'maps': [{'name': 'baldwin-al', 'bytes': 28269445}]}, None)
assert opened == ['http://127.0.0.1:8765/maps/view/baldwin-al'], opened
print('aime_285 fix1 map ok')
# ZIM search area: Search (titles), Search inside zims (full text), Cancel
from PyQt6.QtWidgets import QPushButton
labels = [b.text() for b in x.findChildren(QPushButton)]
for want in ('Search', 'Search inside zims', 'Cancel'): assert want in labels, want
x.zq.setText('water'); x.zim_titles(); c = mn.calls[-1]; assert c[0] == 'GET' and c[1].startswith('/api/zim/search?') and 'water' in c[1]
mn.cbs['/api/zim/search']({'files': 2, 'results': [{'file': '/l/wiki.zim', 'title': 'Water'}]}, None)
assert 'wiki.zim  →  Water' in x.zout.toPlainText() and 'Done in' in x.z_status.text() and not x.z_cancel.isEnabled()
x.zim_search(); rid = x.z_rid; assert rid and x.z_cancel.isEnabled() and 'elapsed' in x.z_status.text()
x.z_tick(); assert mn.calls[-1][1] == '/api/bots/progress?id=' + rid
x.z_progress(rid, {'step': 'Searching inside ZIM 3 of 34: wiki.zim…', 'steps': []}, None); assert 'ZIM 3 of 34' in x.z_status.text()
x.zim_cancel(); assert mn.calls[-1] == ('POST', '/api/bots/cancel', {'id': rid})
mn.cbs['/api/zim/fulltext']({'cancelled': True, 'answer': 'Cancelled. The search was stopped.'}, None)
assert 'Cancelled after' in x.z_status.text() and not x.z_rid and not x.z_cancel.isEnabled()
print('aime_285 fix1 zim buttons ok')
