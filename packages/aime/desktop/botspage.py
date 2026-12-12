"""Bots tab (AIME 2.0). Replaces the X tab. No X API code: X Drafts opens X's own compose page in the browser,
and the person reads and presses Post there. The other starter bots are saved prompts that run as normal AIME chats."""
import urllib.parse
from PyQt6.QtWidgets import QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget

X_COMPOSE = 'https://x.com/intent/post?text='

STARTERS = [
    ('Scam Hunter', 'Checks a message, link or account you paste for common scam signs. Nothing is sent anywhere.',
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
        self.inputs = {}
        for name, about, prompt in STARTERS:
            g = QGroupBox(name); gv = QVBoxLayout(g); lab = QLabel(about); lab.setWordWrap(True); gv.addWidget(lab)
            row = QHBoxLayout(); e = QLineEdit(); e.setPlaceholderText('What should it look at?'); row.addWidget(e, 1)
            run = QPushButton('Run'); run.clicked.connect(lambda _=False, p=prompt, n=name: self.run_bot(n, p)); row.addWidget(run)
            gv.addLayout(row); self.inputs[name] = e; v.addWidget(g)
        v.addStretch(1)

    def _count(self):
        self.x_count.setText(f'{len(self.x_text.toPlainText())} / 280')

    def open_x(self):
        text = self.x_text.toPlainText().strip()
        if text: self.open_url(compose_url(text))

    def prompt_for(self, name, prompt):
        return prompt.replace('{input}', self.inputs[name].text().strip() or '(nothing given; ask me what to look at)')

    def run_bot(self, name, prompt):
        text = self.prompt_for(name, prompt)
        self.main.goto('chat'); self.main.send(text)
