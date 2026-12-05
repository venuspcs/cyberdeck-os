"""1.0.6 checks: fit filter, download confirm, uninstall, eyes hotkey, themes, wording, layout, Home model, settings chevrons."""
import json, os, sys, tempfile
td = tempfile.mkdtemp()
os.environ.update(
    QT_QPA_PLATFORM='offscreen', AIME_GUI_NOSINGLE='1', AIME_NO_MIGRATE='1',
    AIME_CONFIG_DIR=td + '/cfg', XDG_DATA_HOME=td + '/data', XDG_CONFIG_HOME=td + '/config',
    HOME=td + '/home', OLLAMA_HOST='127.0.0.1:1',
)
os.makedirs(td + '/cfg', exist_ok=True)
os.makedirs(td + '/home', exist_ok=True)
json.dump({'jarvis': {'enabled': False}}, open(td + '/cfg/config.json', 'w'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'desktop'))
fails = 0

def ok(c, m):
    global fails
    print(('ok   ' if c else 'FAIL ') + m)
    fails += 0 if c else 1

from local_ai.manage import batch_download_prompt, installed_tool_rows, plan_model_removal, plan_uninstall, visible_model_rows
from jarvis.eyes_activate import DEFAULT_HOTKEY, DEFAULT_PHRASE, accept_eyes_hotkey, is_eyes_phrase
from jarvis.hotkey_script import shortcut_scripts
from jarvis import cfg, theme

rows = [
    {'model': 'small:1b', 'fit': True, 'sizeGB': 1.2},
    {'model': 'huge:70b', 'fit': False, 'sizeGB': 40},
]
shown = visible_model_rows(rows, True)
ok(len(shown) == 1 and shown[0]['model'] == 'small:1b', 'a too-big model is absent when the fit filter is on')
ok(len(visible_model_rows(rows, False)) == 2, 'the filter off still lists the model that does not fit')
installed_rows = [
    {'model': 'qwen3:8b', 'source': 'ollama', 'quant': 'Q4_K_M', 'fit': True, 'sizeGB': 5},
    {'model': 'qwen3:4b', 'source': 'ollama', 'quant': 'Q4_K_M', 'fit': True, 'sizeGB': 2.5},
    {'model': 'org/demo', 'source': 'huggingface', 'quant': 'Q4_K_M', 'fit': True, 'sizeGB': 4},
    {'model': 'org/demo', 'source': 'huggingface', 'quant': 'Q5_K_M', 'fit': True, 'sizeGB': 5},
]
have = ['qwen3:8b', 'hf.co/org/demo:Q4_K_M']
hidden = visible_model_rows(installed_rows, False, have, False)
ok([r['model'] + ':' + r['quant'] for r in hidden] == ['qwen3:4b:Q4_K_M', 'org/demo:Q5_K_M'], 'installed Ollama tags and Hugging Face quants are hidden')
shown_have = visible_model_rows(installed_rows, False, have, True)
ok(len(shown_have) == 4 and sum(1 for r in shown_have if r.get('installed')) == 2, 'Show installed puts Installed on the matching rows and the count is the full list')
prompt = batch_download_prompt(rows)
ok('41.2 GB' in prompt and 'huge:70b' in prompt and 'confirm' in prompt.lower(), 'the download confirm shows the total size')
ok(plan_model_removal([{'provider': 'ollama', 'model': 'qwen'}], False)['ok'] is False, 'model uninstall without confirm does nothing')
plan = plan_model_removal([{'provider': 'ollama', 'model': 'qwen'}, {'provider': 'peer:other', 'model': 'remote'}], True)
ok(plan['remove'] == ['qwen'], 'a peer model is not removed on this machine')

catalog = [
    {'id': 'big-tool', 'name': 'Big tool', 'kind': 'appimage', 'fit_status': 'no', 'fit_reason': 'needs a GPU this machine does not have'},
    {'id': 'small-tool', 'name': 'Small tool', 'kind': 'ollama-model', 'model': 'qwen3:4b', 'fit_status': 'yes', 'fit_reason': 'fits'},
]
state = {
    'big-tool': {'id': 'big-tool', 'path': '/tmp/not-in-tools/big'},
    'small-tool': {'id': 'small-tool', 'kind': 'ollama-model', 'model': 'qwen3:4b', 'path': td + '/data/aime/tools/voice.onnx'},
}
listed = installed_tool_rows(catalog, state)
ok(any(r['id'] == 'big-tool' and r['fit_status'] == 'no' for r in listed), 'a tool that does not fit this machine stays in Installed Tools')
blocked = plan_uninstall(listed, ['big-tool', 'small-tool'], False, [td + '/data/aime/tools'])
ok(blocked['ok'] is False and blocked['delete'] == [], 'tool uninstall without confirm deletes nothing')
allowed = plan_uninstall(listed, ['big-tool', 'small-tool'], True, [td + '/data/aime/tools'])
ok('big-tool' in allowed['ids'] and '/tmp/not-in-tools/big' not in allowed['delete'], 'a path outside the tools folder is not deleted')
ok(any(p.endswith('voice.onnx') for p in allowed['delete']), 'a file inside the tools folder is the one that would be removed')
ok('qwen3:4b' in allowed['ollama'], 'an Ollama tool is removed with the model')

ok(DEFAULT_HOTKEY == 'Meta+E' and DEFAULT_PHRASE == 'activate eyes', 'eyes default to Meta+E and the phrase activate eyes')
ok(accept_eyes_hotkey('Meta+Space', 'Meta+Space') == '', 'Meta+Space cannot activate eyes')
ok(accept_eyes_hotkey('Meta+E', 'F9') == 'Meta+E', 'Meta+E is accepted when talk is another key')
ok(accept_eyes_hotkey('Meta+E', 'Meta+E') == '', 'eyes cannot reuse the current talk key')
ok(is_eyes_phrase('Activate eyes!') and not is_eyes_phrase('look at my screen'), 'the voice phrase matches, a look request does not')
scripts = dict(shortcut_scripts('Meta+Space', 'Ctrl+Alt+T', 'Meta+E'))
ok('aime-hotkey-eyes' in scripts and 'activateEyes' in scripts['aime-hotkey-eyes'], 'the eyes hotkey is its own shortcut script')

root = os.path.join(os.path.dirname(__file__), '..')
gui = open(os.path.join(root, 'desktop', 'aime_gui.py')).read()
ok('(on when two or more are paired' not in gui, 'the old load-balancing wording is gone')
ok('when two or more are paired' in gui, 'the load-balancing wording says when two or more are paired')
ok('Version 1.0.10' in gui, 'About says 1.0.10')
ok(json.load(open(os.path.join(root, 'package.json')))['version'] == '1.0.10', 'package version is 1.0.10')
ok("version: '1.0.10'" in open(os.path.join(root, 'src', 'server.mjs')).read(), 'the service reports 1.0.10')

j = cfg.load()
theme.store_custom_theme(j, 'Night', {'bg': '#101820', 'accent': '#ff8800', 'text': '#f4f7f8'}, 'VT323', 'Noto Sans', 18)
cfg.save(j)
again = cfg.load()
spec = theme.theme_spec(again)
ok(again.get('themeName') == 'Night' and spec and spec['colors']['accent'] == '#ff8800', 'a saved custom theme reloads')
custom_css = theme.stylesheet(False, spec)
ok('#ff8800' in custom_css and 'Noto Sans' in custom_css, 'the custom theme reaches the stylesheet')
jarvis_css = theme.stylesheet(False, None)
ok('#00ffcc' in jarvis_css and 'VT323' in jarvis_css, 'Jarvis colors and the heading font stay in place')
try:
    theme.store_custom_theme(again, 'Jarvis', {'bg': '#000', 'accent': '#fff'})
    ok(False, 'Jarvis cannot be overwritten')
except ValueError:
    ok(True, 'Jarvis cannot be overwritten')

try:
    import PyQt6  # noqa
except ImportError:
    print('SKIP qt portion (PyQt6 not installed)')
    print('PASS aime 1.0.6' if not fails else 'FAIL aime 1.0.6')
    sys.exit(1 if fails else 0)

from PyQt6.QtCore import QEvent, QPointF, Qt
from PyQt6.QtGui import QEnterEvent, QKeyEvent, QMouseEvent
from PyQt6.QtWidgets import QApplication
import aime_gui
aime_gui.ensure_service = lambda: True
aime_gui.http = lambda *a, **k: {}
app = QApplication([])
aime_gui.DISP = aime_gui.Dispatcher()
from disclose import Disclosure
from local_ai.page import LocalAiPage

page = LocalAiPage()
page.resize(480, 520)
page.show()
app.processEvents()
ok(page.installed_box.title() == 'Installed Models', 'Installed Models is labeled')
ok(not hasattr(page, 'b_find'), 'the Tools section has no Find models button')
ok([page.b_refresh.text(), page.b_search_third.text(), page.b_license.text(), page.b_install.text()] == ['Refresh hardware', 'Search 3rd party sources', 'Read license of selected row', 'Install ticked tools…'] and not page.b_search_third.isEnabled(), 'the Tools row is refresh, search, license, and install')
ok(page.b_model_search.text() == 'Search', 'model search stays on the model database')
ok(page.third_party.text() == 'Check 3rd Party Sources' and page.third_party.isChecked() is False, 'third-party catalogs are off until the user ticks the box')
ok(page.tools_box.title() == 'Installed Tools', 'Installed Tools is labeled')
ok(page.database_box.title() == 'Model database', 'Model database is labeled')
from PyQt6.QtWidgets import QGroupBox
box_titles = []
parent_lay = page.installed_box.parentWidget().layout()
for i in range(parent_lay.count()):
    widget = parent_lay.itemAt(i).widget()
    if isinstance(widget, QGroupBox):
        box_titles.append(widget.title())
ok(box_titles[:4] == ['Installed Models', 'Model database', 'Installed Tools', 'Tools'], 'Local AI sections are models, database, installed tools, then tools')
from sectionresize import HeightGrip, VerticalSection
sections = [page.models_section, page.tools_section, page.catalog_section, page.results_section, page.log_section]
ok(all(isinstance(s, VerticalSection) and isinstance(s.grip, HeightGrip) for s in sections), 'each Local AI list has its own resize grip')
ok(len({s.key for s in sections}) == 5, 'each grip remembers a different section')
ok(all(s.grip.cursor().shape() == Qt.CursorShape.SizeVerCursor for s in sections), 'the grips drag up and down')
ok(page.model_table.wordWrap() is False, 'the license column stays on one line')
from PyQt6.QtWidgets import QHeaderView
db = page.model_table.horizontalHeader()
ok(db.sectionResizeMode(2) == QHeaderView.ResizeMode.Interactive, 'Source can be dragged')
ok(db.sectionResizeMode(3) == QHeaderView.ResizeMode.Interactive, 'Size can be dragged')
ok(db.sectionResizeMode(4) == QHeaderView.ResizeMode.Interactive, 'Quant can be dragged')
ok(db.sectionResizeMode(5) == QHeaderView.ResizeMode.Interactive, 'License can be dragged')
ok(db.sectionResizeMode(6) == QHeaderView.ResizeMode.Interactive, 'This machine can be dragged')
ok(db.sectionResizeMode(1) == QHeaderView.ResizeMode.Stretch, 'the Model column fills leftover space')
ok(page.table.horizontalHeader().sectionResizeMode(2) == QHeaderView.ResizeMode.Stretch, 'What it does fills leftover space')
ok(page.installed_tools.horizontalHeader().sectionResizeMode(1) == QHeaderView.ResizeMode.Stretch, 'the Tool column fills leftover space')
page.model_table.horizontalHeader().resizeSection(2, 180)
from PyQt6.QtTest import QTest
QTest.qWait(400)
from local_ai.columns import load_column_states
saved = load_column_states()
ok('models.database' in saved and saved['models.database'], 'column widths are saved in the config folder')
page.model_table.horizontalHeader().sectionHandleDoubleClicked.emit(3)
app.processEvents()
before = page.results_section.height()
page.results_section.apply_height(before + 90)
page.results_section.persist()
app.processEvents()
ok(page.results_section.height() == before + 90, 'the results list grows taller')
models_h = page.models_section.height()
grip = page.models_section.grip
local = QPointF(6, 6)
glob = grip.mapToGlobal(local)
grip.mousePressEvent(QMouseEvent(QEvent.Type.MouseButtonPress, local, glob, Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
grip.mouseMoveEvent(QMouseEvent(QEvent.Type.MouseMove, local, QPointF(glob.x(), glob.y() + 50), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
ok(page.models_section.height() == models_h + 50 and page.tools_section.height() != models_h + 50, 'dragging Installed Models does not resize Installed Tools')
grip.mouseReleaseEvent(QMouseEvent(QEvent.Type.MouseButtonRelease, local, glob, Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))
ok(grip.focusPolicy() == Qt.FocusPolicy.StrongFocus, 'the grip can take keyboard focus')
keyed = page.tools_section.height()
page.tools_section.grip.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Down, Qt.KeyboardModifier.NoModifier))
ok(page.tools_section.height() == keyed + 24, 'Down lengthens the list')
page.tools_section.grip.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Up, Qt.KeyboardModifier.NoModifier))
ok(page.tools_section.height() == keyed, 'Up shortens the list')
import sectionresize
real_save = sectionresize.save_height
def broken_save(*_a, **_k):
    raise OSError('read only')
sectionresize.save_height = broken_save
try:
    page.tools_section.persist()
    ok(True, 'a failed height save does not escape the grip')
finally:
    sectionresize.save_height = real_save
ok(page.database_box.minimumWidth() == 0, 'a narrow window can shrink the model filters')
ok(page.log_section.height() >= 96, 'the install log keeps a visible height')
page.find_models = lambda: None
page.model_rows = rows
page.model_fit.setChecked(True)
kept = visible_model_rows(page.model_rows, page.model_fit.isChecked())
ok(all(r.get('fit') for r in kept) and not any(r['model'] == 'huge:70b' for r in kept), 'the page filter hides the too-big model')

w = aime_gui.Main()
w.show()
app.processEvents()
found = {s.key for s in w.findChildren(VerticalSection)}
for key in ('tools.installed_models', 'tools.installed_tools', 'tools.catalog', 'tools.model_results', 'tools.install_log', 'jobs.list', 'jobs.detail', 'peers.online', 'projects.list', 'settings.log', 'x.accounts', 'x.drafts', 'x.log'):
    ok(key in found, key + ' has a resize grip')
headers = w.findChildren(Disclosure)
ok(len(headers) >= 6, 'settings sections are disclosures')
sample = headers[0]
ok(sample.header.minimumHeight() >= 44, 'the settings header is tall enough to hit')
ok('28px' in sample.header.styleSheet() and 'discloseChevron' in sample.header.styleSheet(), 'the chevron is large')
ok(sample.is_open() and not sample.body.isHidden(), 'a section starts open')
sample.header.enterEvent(QEnterEvent(QPointF(8, 8), QPointF(8, 8), QPointF(8, 8)))
ok(sample.header.property('hover') is True, 'the header has a hover state')
click = QMouseEvent(QEvent.Type.MouseButtonRelease, QPointF(12, 12), QPointF(12, 12), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
sample.header.mouseReleaseEvent(click)
ok(not sample.is_open() and sample.body.isHidden(), 'clicking the header toggles the whole section')
sample.header.mouseReleaseEvent(click)

w.c_model.addItem(aime_gui.AUTO)
w.c_model.addItem('ollama/qwen')
w.c_model.setCurrentText('ollama/qwen')
w.projects = [{'name': 'scratch', 'model': {'provider': 'ollama', 'model': 'qwen'}}]
w.c_proj.addItem('scratch')
w._model_picked = False
w._work_active = False
w.sync_project_model()
ok(w.c_model.currentText() == aime_gui.AUTO, 'Home model defaults to Auto on launch')
w._model_picked = True
w.c_model.setCurrentText('ollama/qwen')
w._work_seen = True
w._work_active = True
w.note_work(False)
ok(w.c_model.currentText() == aime_gui.AUTO and w._model_picked is False, 'Home model returns to Auto when the work ends')

print('PASS aime 1.0.6' if not fails else 'FAIL aime 1.0.6')
sys.exit(1 if fails else 0)
