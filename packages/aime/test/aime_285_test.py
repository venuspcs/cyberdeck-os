"""AIME 2.8.5 GUI: Extras box (add-ons, security, ZIM full-text, maps, images, browser agent)."""
import os, sys
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'desktop'))
from PyQt6.QtWidgets import QApplication, QWidget, QMessageBox
app = QApplication.instance() or QApplication([])
import extraspage

class Main(QWidget):
    def __init__(self): super().__init__(); self.calls = []; self.cbs = {}
    def run_bg_http(self, m, p, b, t, cb): self.calls.append((m, p, b)); self.cbs[p.split('?')[0]] = cb
    def goto(self, k): pass

mn = Main(); x = extraspage.ExtrasBox(mn)
ADD = {'folder': '/media/x/AIME/Addons', 'free': 50e9, 'addons': [
    {'id': 'kiwix-tools', 'name': 'ZIM full-text search tool', 'size': 9e6, 'installed': False, 'unavailable': '', 'job': None},
    {'id': 'sd-model', 'name': 'Image model', 'size': 1.57e9, 'installed': False, 'unavailable': '', 'job': {'got': 5e8, 'total': 1.57e9, 'done': False, 'error': ''}},
    {'id': 'sd-engine', 'name': 'Image engine', 'size': 0, 'installed': False, 'unavailable': 'no ARM64 build is published yet', 'job': None}]}
x.show_addons(ADD, None)
assert x.table.rowCount() == 3 and x.table.item(1, 1).text() == '1.57 GB' and x.table.item(1, 2).text().startswith('Downloading 500.0 MB of 1.57 GB (31%)')
assert 'ARM64' in x.table.item(2, 2).text() and 'Saving to /media/x/AIME/Addons' in x.folder.text() and x.timer.isActive()
# download asks first, then too-big asks again with No as default
x.table.selectRow(0)
extraspage.QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)
x.download(False); assert mn.calls[-1] == ('POST', '/api/addons/download', {'id': 'kiwix-tools', 'force': False})
asked = []
class FakeBox:
    Icon = QMessageBox.Icon
    def __init__(self, *a): asked.append(a[2])
    def setDefaultButton(self, b): self.d = b
    def exec(self): return QMessageBox.StandardButton.No
real = extraspage.QMessageBox; extraspage.QMessageBox = type('QB', (), {'Icon': QMessageBox.Icon, 'StandardButton': QMessageBox.StandardButton, '__new__': lambda c, *a: FakeBox(*a), 'question': staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes), 'warning': staticmethod(lambda *a, **k: None), 'information': staticmethod(lambda *a, **k: None)})
mn.cbs['/api/addons/download']({'started': False, 'error': 'too big: needs 1.57 GB, only 1 GB free'}, None); assert asked and 'too big' in asked[0]
x.cancel(); assert mn.calls[-1] == ('POST', '/api/addons/cancel', {'id': 'kiwix-tools'})
# security: progress view and findings text
x.sec_lan.setChecked(True); x.security(); m, p, b = mn.calls[-1]; assert p == '/api/security/scan' and b['lan'] is True and b['runId']
t = extraspage.security_text({'scope': 'this computer', 'firewall': 'active', 'findings': [{'level': 'warn', 'text': 'Port 11434 open'}], 'listening': [{'port': 22, 'proto': 'tcp', 'everyone': True}], 'log': '/media/x/AIME/Security/c.json'})
assert '⚠️ Port 11434' in t and '22/tcp (everyone)' in t and 'Saved to' in t
# zim
x.zq.setText('water'); x.zim_search(); c = mn.calls[-1]; assert c[:2] == ('POST', '/api/zim/fulltext') and c[2]['q'] == 'water' and c[2]['runId']
mn.cbs['/api/zim/fulltext']({'files': 1, 'results': [{'file': '/l/wiki.zim', 'path': 'A/Water'}]}, None); assert 'wiki.zim  →  A/Water' in x.zout.toPlainText()
# maps
x.load_maps(); mn.cbs['/api/maps']({'port': 8765, 'regions': [{'id': 'baldwin-al', 'name': 'Baldwin County, Alabama', 'maxzoom': 15}], 'maps': [{'name': 'baldwin-al', 'bytes': 5e7}]}, None)
assert x.region.count() == 1 and x.maps.count() == 1 and x.port == 8765
x.map_get(True); m, p, b = mn.calls[-1]; assert p == '/api/maps/extract' and b['region'] == 'baldwin-al' and b['dry'] is True
# image
x.iprompt.setText('a red barn'); x.make_image(); m, p, b = mn.calls[-1]; assert p == '/api/image/make' and b['prompt'] == 'a red barn'
# browser helpers
assert 'password' in extraspage.action_js({'do': 'type', 'n': 2, 'text': 'x'}) and 'requestSubmit' in extraspage.action_js({'do': 'type', 'n': 2, 'text': 'x', 'enter': True})
assert extraspage.describe({'do': 'click', 'n': 3}) == 'Click item [3]'
print('aime_285 gui ok')
