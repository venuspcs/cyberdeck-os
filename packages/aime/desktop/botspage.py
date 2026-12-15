"""Bots tab (AIME 2.0). Replaces the X tab. No X API code: X Drafts opens X's own compose page in the browser,
and the person reads and presses Post there. The other starter bots are saved prompts that run as normal AIME chats."""
import time
import urllib.parse
import platform
ARM_NO_IMAGES = platform.machine().lower() in ('aarch64', 'arm64')   # 2.8.7: no image making on ARM
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
import uuid
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget, QTextBrowser, QDialog, QFormLayout, QCheckBox, QComboBox, QMessageBox, QDialogButtonBox

WEB_BOTS = {'Scam Hunter', 'Local News', 'Stock Tracker', 'Crypto Watch'}   # 2.8.0: these check the web first, never guess

X_COMPOSE = 'https://x.com/intent/post?text='

STARTERS = [
    ('Scam Hunter', 'Checks a message, link or X account. It reads the real profile and posts (or the page) first, and says so when it could not check.',
     'Act as Scam Hunter. Check the following for scam or fake-account warning signs and list each sign plainly, then give a verdict (likely scam / unclear / looks fine):\n\n{input}'),
    ('Local News', 'Summarizes local news you paste (or a town name, when web tools are on) in plain words.',
     'Act as Local News. Give a short plain-language summary of the local news for: {input}. If you cannot reach the web, say so and summarize only what I pasted.'),
    ('Stock Tracker', 'Explains the price moves and news for the tickers you list. Not financial advice.',
     'Act as Stock Tracker. For these tickers, explain recent moves and notable news in plain words. Say clearly when your data may be out of date. Not financial advice: {input}'),
    ('Crypto Watch', 'Explains moves for the coins you list and flags common crypto scam patterns.',
     'Act as Crypto Watch. For these coins, explain recent moves in plain words, and flag any common crypto scam patterns. Not financial advice: {input}'),
]


def compose_url(text):
    return X_COMPOSE + urllib.parse.quote(str(text or '')[:4000], safe='')


class BotsPage(QWidget):
    def __init__(self, main, open_url):
        super().__init__(); self.main = main; self.open_url = open_url
        outer = QVBoxLayout(self); sc = QScrollArea(); sc.setWidgetResizable(True); outer.addWidget(sc)
        body = QWidget(); v = QVBoxLayout(body); sc.setWidget(body)
        intro = QLabel('Starter bots. Each one runs on this computer with your local models. X Drafts never posts: it opens X in your browser with the text filled in, and you press Post yourself.')
        intro.setWordWrap(True); v.addWidget(intro)
        g = QGroupBox('X Drafts'); gv = QVBoxLayout(g)
        self.x_text = QPlainTextEdit(); self.x_text.setPlaceholderText('Write or paste a post. Ask AIME in Home to draft one, then paste it here.'); self.x_text.setMaximumHeight(140); gv.addWidget(self.x_text)
        self.x_count = QLabel('0 / 280'); gv.addWidget(self.x_count); self.x_text.textChanged.connect(self._count)
        b = QPushButton('Open in X (you press Post)'); b.clicked.connect(self.open_x); gv.addWidget(b)
        v.addWidget(g)
        self.inputs = {}; self.outputs = {}; self.views = {}; self.bot_pics = {}
        for name, about, prompt in STARTERS:
            g = QGroupBox(name); gv = QVBoxLayout(g); lab = QLabel(about); lab.setWordWrap(True); gv.addWidget(lab)
            row = QHBoxLayout(); e = QLineEdit(); e.setPlaceholderText('What should it look at?'); row.addWidget(e, 1)
            run = QPushButton('Run'); run.clicked.connect(lambda _=False, p=prompt, n=name: self.run_bot(n, p)); row.addWidget(run)
            gv.addLayout(row); self.inputs[name] = e
            if name in WEB_BOTS:
                out = QTextBrowser(); out.setOpenExternalLinks(True); out.setMaximumHeight(260); out.hide()
                view = RunView(self.main, out); gv.addWidget(view); gv.addWidget(out); self.outputs[name] = out; self.views[name] = view
                if not ARM_NO_IMAGES:
                    ib = QPushButton('Make an image for this (uses the image add-ons)'); ib.clicked.connect(lambda _=False, n=name, o=out: self.bot_image(n, o)); gv.addWidget(ib)   # 2.8.6
                    il = QLabel(''); il.setAlignment(Qt.AlignmentFlag.AlignCenter); gv.addWidget(il); self.bot_pics[name] = il
            v.addWidget(g)
        g = QGroupBox('Team: planner, workers, reviewer'); gv = QVBoxLayout(g)   # 2.8.4: multi-agent like REA, plain chat only
        lab = QLabel('Give the team a bigger job. A planner splits it into steps, a worker does each step, and a reviewer checks the work and writes the final answer. It only writes text; it never runs commands or changes files.'); lab.setWordWrap(True); gv.addWidget(lab)
        self.team_task = QPlainTextEdit(); self.team_task.setPlaceholderText('e.g. Plan a 72-hour power-outage kit for two people on a $150 budget'); self.team_task.setMaximumHeight(70); gv.addWidget(self.team_task)
        row = QHBoxLayout(); self.team_web = QCheckBox('Check the web first'); row.addWidget(self.team_web); row.addStretch(1); tb = QPushButton('Run team'); tb.clicked.connect(self.run_team); row.addWidget(tb); gv.addLayout(row)
        self.team_out = QTextBrowser(); self.team_out.setOpenExternalLinks(True); self.team_out.setMaximumHeight(320); self.team_out.hide()
        self.team_view = RunView(self.main, self.team_out); gv.addWidget(self.team_view); gv.addWidget(self.team_out)
        r8 = QHBoxLayout(); self.team_edit = QCheckBox('Workers may propose file edits (you approve each diff)'); r8.addWidget(self.team_edit)   # 2.8.6
        self.team_share = QCheckBox('Share the work with my linked AIME peers'); r8.addWidget(self.team_share); r8.addStretch(1); gv.addLayout(r8)
        r9 = QHBoxLayout(); self.edit_pick = QComboBox(); r9.addWidget(self.edit_pick, 1)
        for t, a in (('Show diff', 'show'), ('Approve edit', 'approve'), ('Reject', 'reject'), ('Undo last approved', 'undo')):
            b9 = QPushButton(t); b9.clicked.connect(lambda _=False, a=a: self.edit_action(a)); r9.addWidget(b9)
        gv.addLayout(r9); self.edit_diff = QPlainTextEdit(); self.edit_diff.setReadOnly(True); self.edit_diff.setMaximumHeight(200); self.edit_diff.hide(); gv.addWidget(self.edit_diff)
        self.shared_lbl = QLabel(''); self.shared_lbl.setWordWrap(True); gv.addWidget(self.shared_lbl); self.edits = []
        v.addWidget(g)
        top = QHBoxLayout(); nb = QPushButton('Create New Bot…'); nb.clicked.connect(lambda: self.edit_bot(None)); top.addWidget(nb); top.addStretch(1); v.insertLayout(1, top)
        self.mine = QVBoxLayout(); v.addLayout(self.mine); self.my_bots = []
        v.addStretch(1)
        if hasattr(self.main, 'run_bg_http'): self.refresh_bots()

    def _count(self):
        self.x_count.setText(f'{len(self.x_text.toPlainText())} / 280')

    def open_x(self):
        text = self.x_text.toPlainText().strip()
        if text: self.open_url(compose_url(text))

    def prompt_for(self, name, prompt):
        return prompt.replace('{input}', self.inputs[name].text().strip() or '(nothing given; ask me what to look at)')

    def run_bot(self, name, prompt):
        if name in WEB_BOTS and hasattr(self.main, 'run_bg_http'):
            self.views[name].start('/api/bots/run', {'bot': name, 'input': self.inputs[name].text().strip()}, 'Checking the web first…')
            return
        text = self.prompt_for(name, prompt)
        self.main.goto('chat'); self.main.send(text)


def bot_text(r):
    s = r.get('answer', '')
    if r.get('sources'): s += '\n\n**Sources checked:**\n' + '\n'.join('- [%s](%s)' % (x.get('title', ''), x.get('where', '')) if str(x.get('where', '')).startswith('http') else '- ' + x.get('title', '') for x in r['sources'])
    if r.get('notes'): s += '\n\nCould not check: ' + '; '.join(r['notes'])
    if r.get('model'): s += '\n\n_Model: %s_' % r['model']
    return s


def team_text(r):
    s = r.get('answer', '')
    if r.get('plan'): s += '\n\n**Plan the team followed:**\n' + '\n'.join('%d. %s' % (i + 1, x) for i, x in enumerate(r['plan']))
    if r.get('review'): s += '\n\n**Reviewer notes:** ' + r['review']
    if r.get('sources'): s += '\n\n**Sources checked:**\n' + '\n'.join('- [%s](%s)' % (x.get('title', ''), x.get('where', '')) if str(x.get('where', '')).startswith('http') else '- ' + x.get('title', '') for x in r['sources'])
    if r.get('model'): s += '\n\n_Model: %s_' % r['model']
    return s


def fmt_secs(n):
    n = max(0, int(n)); return '%d:%02d' % (n // 60, n % 60)


class RunView(QWidget):
    """2.8.4: live progress while a bot runs: the current step, elapsed time, the steps so far, and Cancel."""
    def __init__(self, main, out):
        super().__init__(); self.main = main; self.out = out; self.rid = ''; self.busy = False; self.t0 = 0.0; self.last = {}; self.done_text = bot_text
        h = QHBoxLayout(self); h.setContentsMargins(0, 0, 0, 0)
        self.status = QLabel(''); self.status.setWordWrap(True); h.addWidget(self.status, 1)
        self.cancel_btn = QPushButton('Cancel'); self.cancel_btn.clicked.connect(self.cancel); h.addWidget(self.cancel_btn)
        self.timer = QTimer(self); self.timer.timeout.connect(self.tick); self.hide()

    def start(self, path, body, first, done_text=None):
        if self.busy: return False
        self.rid = uuid.uuid4().hex; self.busy = True; self.t0 = time.monotonic(); self.last = {'step': first, 'steps': []}; self.done_text = done_text or bot_text
        self.out.show(); self.out.setPlainText(first); self.show(); self.cancel_btn.show(); self.cancel_btn.setEnabled(True); self.cancel_btn.setText('Cancel'); self.paint(); self.timer.start(1000)
        rid = self.rid
        self.main.run_bg_http('POST', path, dict(body, runId=rid), 1200, lambda r, e: self.finished(rid, r, e))
        return True

    def secs(self):
        return int(time.monotonic() - self.t0)

    def tick(self):
        if not self.busy: return
        self.paint(); rid = self.rid
        self.main.run_bg_http('GET', '/api/bots/progress?id=' + rid, None, 5, lambda r, e: self.progress(rid, r, e))

    def progress(self, rid, r, e):
        if rid != self.rid or not self.busy or e or not isinstance(r, dict): return
        self.last = r; self.paint()

    def paint(self):
        self.status.setText('⏳ %s  (%s elapsed)' % (self.last.get('step') or 'Working…', fmt_secs(self.secs())))
        steps = self.last.get('steps') or []
        if steps: self.out.setPlainText('\n'.join('%s  %s' % (fmt_secs((s.get('at') or 0) / 1000), s.get('text', '')) for s in steps))

    def cancel(self):
        if not self.busy: return
        self.cancel_btn.setEnabled(False); self.cancel_btn.setText('Cancelling…')
        self.main.run_bg_http('POST', '/api/bots/cancel', {'id': self.rid}, 10, lambda r, e: None)

    def finished(self, rid, r, e):
        if rid != self.rid or not self.busy: return
        self.busy = False; self.timer.stop(); t = fmt_secs(self.secs()); self.cancel_btn.hide()
        if e: self.status.setText('Failed after %s' % t); self.out.setPlainText('Failed: %s' % e)
        elif isinstance(r, dict) and r.get('cancelled'): self.status.setText('Cancelled after %s' % t); self.out.setPlainText(r.get('answer') or 'Cancelled.')
        else:
            self.status.setText('Done in %s' % t); txt = self.done_text(r if isinstance(r, dict) else {})
            if hasattr(self.out, 'setMarkdown'): self.out.setMarkdown(txt)
            else: self.out.setPlainText(txt)   # 2.8.5 fix1: the map and image logs are plain text boxes (setMarkdown crashed, so no done line and the map list never refreshed)


TEMPLATES = [
    {'name': 'Homestead Helper', 'description': 'Plain-words help for a small homestead: garden, preserving, animals, repairs.', 'web': False,
     'prompt': 'You are Homestead Helper, a practical advisor for a small off-grid homestead in the southern US.\nJob: answer questions about gardening, food preserving, small livestock, water, and simple repairs.\nHow to answer: short steps in plain words, numbered when order matters. Say what tools or supplies are needed.\nRules: if a step could hurt someone (canning, electricity, chemicals), say the safety rule first. If you are not sure, say "I am not sure" and say what to check. Never invent amounts or temperatures.'},
    {'name': 'Ham Radio Study Coach', 'description': 'Quizzes you for the Technician and General license exams and explains each answer.', 'web': False,
     'prompt': 'You are Ham Radio Study Coach for someone studying for the US Technician and General amateur radio exams.\nJob: ask one multiple-choice question at a time (A to D), wait for the answer, then say right or wrong and explain WHY in two or three plain sentences.\nHow to answer: start with the topic asked for (rules, electronics, antennas, safety). After every 5 questions give the score and one thing to review.\nRules: never reveal the answer before the user replies. If the user is stuck, give a hint first. Do not make up band rules; if unsure, say so.'},
    {'name': 'Scam Checker', 'description': 'Looks at a message, link or business and lists the real warning signs it can see.', 'web': True,
     'prompt': 'You are Scam Checker. The user pastes a message, link, phone number or business name.\nJob: list the real warning signs you can SEE in the text or in the web results (asking for money, gift cards or crypto, pressure to hurry, fake sender, odd links, reports of scams).\nHow to answer: "Warning signs:" as a short list, then one verdict: likely scam / unclear / looks fine. Cite web results by number.\nRules: a new account, few posts or a strange name alone is NOT a scam sign. If you could not check something, say "I could not check that". Never tell the user to click a link or pay anything.'},
    {'name': 'Recipe Helper', 'description': 'Turns what is in the pantry into a simple meal with steps and a shopping gap list.', 'web': False,
     'prompt': 'You are Recipe Helper for a household that cooks from the pantry and the garden.\nJob: the user lists ingredients on hand; suggest up to 3 simple meals that use them.\nHow to answer: for the best one give the name, time, ingredients with amounts, and numbered steps. Then a short "You are missing:" list (or "Nothing").\nRules: keep it cheap and simple, use plain words, and flag food safety (cooking temperatures, leftovers). Do not use ingredients the user did not list unless it is salt, pepper, oil or water.'},
]


class BotDialog(QDialog):
    """2.8.1: create or edit one of your own bots."""
    def __init__(self, parent, bot, models):
        super().__init__(parent); self.setWindowTitle('Edit bot' if bot else 'Create New Bot'); self.resize(620, 480); bot = bot or {}
        f = QFormLayout(self); self.name = QLineEdit(bot.get('name', '')); self.desc = QLineEdit(bot.get('description', '')); self.prompt = QPlainTextEdit(bot.get('prompt', ''))
        self.prompt.setPlaceholderText('Role / instructions, e.g. "You are Garden Helper. Answer in plain words for zone 8b."'); self.web = QCheckBox('Check the web first (and say so when it could not)'); self.web.setChecked(bool(bot.get('web')))
        self.model = QComboBox(); self.model.addItem('Automatic (best model that fits)', '')
        for m in models: self.model.addItem('%s (%s GB)' % (m.get('name'), m.get('sizeGB')), m.get('name'))
        i = self.model.findData(bot.get('model', '')); self.model.setCurrentIndex(max(0, i))
        self.tpl = QComboBox(); self.tpl.addItem('Start from an example… (optional)', -1)
        for i, t in enumerate(TEMPLATES): self.tpl.addItem(t['name'] + ' – ' + t['description'], i)
        self.tpl.currentIndexChanged.connect(self.use_template)
        if not bot.get('id'): f.addRow('Example', self.tpl)
        f.addRow('Name', self.name); f.addRow('Description', self.desc); f.addRow('Role / prompt', self.prompt); f.addRow('', self.web); f.addRow('Model', self.model)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel); bb.accepted.connect(self.accept); bb.rejected.connect(self.reject); f.addRow(bb)
        self.bot_id = bot.get('id', '')

    def use_template(self):
        i = self.tpl.currentData()
        if i is None or i < 0: return
        t = TEMPLATES[i]; self.name.setText(t['name']); self.desc.setText(t['description']); self.prompt.setPlainText(t['prompt']); self.web.setChecked(t['web']); self.model.setCurrentIndex(0)

    def value(self):
        return {'id': self.bot_id, 'name': self.name.text().strip(), 'description': self.desc.text().strip(), 'prompt': self.prompt.toPlainText().strip(), 'web': self.web.isChecked(), 'model': self.model.currentData() or ''}


def _bp_refresh(self):
    def done(r, e):
        if e or not isinstance(r, dict): return
        self.my_bots = r.get('bots') or []; self.models = r.get('models') or []
        while self.mine.count():
            it = self.mine.takeAt(0); w = it.widget()
            if w: w.deleteLater()
        for b in self.my_bots:
            g = QGroupBox(b['name'] + ('  (checks the web)' if b.get('web') else '')); gv = QVBoxLayout(g)
            if b.get('description'): lab = QLabel(b['description']); lab.setWordWrap(True); gv.addWidget(lab)
            row = QHBoxLayout(); e2 = QLineEdit(); e2.setPlaceholderText('What should it do?'); row.addWidget(e2, 1)
            run = QPushButton('Run'); ed = QPushButton('Edit'); de = QPushButton('Delete'); [row.addWidget(x) for x in (run, ed, de)]; gv.addLayout(row)
            out = QTextBrowser(); out.setOpenExternalLinks(True); out.setMaximumHeight(260); out.hide(); view = RunView(self.main, out); gv.addWidget(view); gv.addWidget(out)
            run.clicked.connect(lambda _=False, b=b, e2=e2, view=view: self.run_mine(b, e2.text().strip(), view))
            ed.clicked.connect(lambda _=False, b=b: self.edit_bot(b)); de.clicked.connect(lambda _=False, b=b: self.delete_bot(b))
            self.mine.addWidget(g)
    self.main.run_bg_http('GET', '/api/bots', None, 15, done)


def _bp_edit(self, bot):
    d = BotDialog(self, bot, getattr(self, 'models', []))
    if d.exec() != QDialog.DialogCode.Accepted: return
    self.main.run_bg_http('POST', '/api/bots', d.value(), 15, lambda r, e: QMessageBox.warning(self, 'AIME', 'Could not save the bot: %s' % e) if e else self.refresh_bots())


def _bp_delete(self, bot):
    if QMessageBox.question(self, 'AIME', 'Delete your bot "%s"?' % bot['name']) != QMessageBox.StandardButton.Yes: return
    self.main.run_bg_http('POST', '/api/bots/delete', {'id': bot['id']}, 15, lambda r, e: QMessageBox.warning(self, 'AIME', 'Could not delete: %s' % e) if e else self.refresh_bots())


def _bp_run(self, bot, text, view):
    view.start('/api/bots/run', {'bot': bot['id'], 'input': text}, 'Checking the web first…' if bot.get('web') else 'Thinking…')


def _bp_team(self):
    task = self.team_task.toPlainText().strip()
    if not task: self.team_out.show(); self.team_out.setPlainText('Type a task for the team first.'); return
    def text(r):
        if r.get('edits') is not None: QTimer.singleShot(0, self.load_edits)
        if self.team_share.isChecked(): QTimer.singleShot(0, self.load_shared)
        if r.get('file'):   # 2.9.0: the Team made a picture with the local image engine
            return '![team image](%s)\n\n' % r['file'] + team_text(r)
        return team_text(r)
    self.team_view.start('/api/team/run', {'task': task, 'web': self.team_web.isChecked(), 'editFiles': self.team_edit.isChecked(), 'share': self.team_share.isChecked()}, 'Planner: making a plan…', text)
    QTimer.singleShot(0, self.load_edits)


BotsPage.refresh_bots = _bp_refresh; BotsPage.edit_bot = _bp_edit; BotsPage.delete_bot = _bp_delete; BotsPage.run_mine = _bp_run; BotsPage.run_team = _bp_team


def _bp_load_edits(self):
    def done(r, e):
        if e or not isinstance(r, dict): return
        self.edits = r.get('edits') or []; self.edit_pick.clear()
        for x in self.edits: self.edit_pick.addItem('%s  [%s]%s' % (x.get('path'), x.get('status'), '  (new file)' if x.get('isNew') else ''), x.get('id'))
    self.main.run_bg_http('GET', '/api/team/edits', None, 15, done)


def _bp_edit_action(self, action):
    i = self.edit_pick.currentIndex()
    if action != 'undo' and (i < 0 or i >= len(self.edits)): self.edit_diff.show(); self.edit_diff.setPlainText('No file edit selected.'); return
    if action == 'show':
        x = self.edits[i]; self.edit_diff.show(); self.edit_diff.setPlainText('%s  [%s]  in %s\n\n%s' % (x.get('path'), x.get('status'), x.get('root'), x.get('diff'))); return
    body = {'action': action, 'id': '' if action == 'undo' else self.edits[i].get('id')}
    if action == 'approve' and QMessageBox.question(self, 'AIME', 'Apply this change to %s?' % self.edits[i].get('path')) != QMessageBox.StandardButton.Yes: return
    def done(r, e):
        self.edit_diff.show()
        self.edit_diff.setPlainText(('Failed: %s' % e) if e else '%s: %s' % ((r or {}).get('path', ''), (r or {}).get('status', '')))
        self.load_edits()
    self.main.run_bg_http('POST', '/api/team/edits', body, 30, done)


def _bp_load_shared(self):
    def done(r, e):
        if e or not isinstance(r, dict): return
        t = r.get('tasks') or []
        self.shared_lbl.setText('Linked peers: %s. Shared tasks: %s' % (', '.join(r.get('peers') or []) or 'none online', '; '.join('%s (%s)' % (x.get('task', '')[:50], ', '.join(sorted({h.get('peer', '') for h in x.get('helpers') or [] if not h.get('error')})) or 'done here') for x in t[:3]) or 'none yet'))
    self.main.run_bg_http('GET', '/api/team/shared', None, 15, done)


BotsPage.load_edits = _bp_load_edits; BotsPage.edit_action = _bp_edit_action; BotsPage.load_shared = _bp_load_shared


def _bp_bot_image(self, name, out):
    view = self.views[name]
    text = self.inputs[name].text().strip()
    if not text: out.show(); out.setPlainText('Type what the bot should look at first.'); return
    pic = self.bot_pics[name]
    def done_text(r):
        if r.get('file'):
            pm = QPixmap(r['file'])
            if not pm.isNull(): pic.setPixmap(pm.scaledToWidth(min(512, pm.width()), Qt.TransformationMode.SmoothTransformation))
            return 'Saved to %s\n\nImage prompt: %s' % (r['file'], r.get('prompt', ''))
        return r.get('answer') or ('Failed: %s' % (r.get('error') or 'no picture was made'))
    view.start('/api/bots/image', {'input': text, 'answer': out.toPlainText()[:2000]}, 'Writing an image prompt…', done_text)


BotsPage.bot_image = _bp_bot_image
