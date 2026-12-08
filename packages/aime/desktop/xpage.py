"""X accounts (official API) and one embedded browser profile.

The API keeps each account's token on its own. The browser is a separate path: one profile the
person signs into, human-paced, and it stops on a login, a code, a captcha, or a warning.
Publishing a drafted warning waits for a click unless auto-post is turned on.
"""
import json, os, urllib.error, urllib.parse, urllib.request
from PyQt6.QtCore import QTimer, Qt, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (QCheckBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                             QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QSpinBox, QSplitter,
                             QVBoxLayout, QWidget)

WARNING = ('Automating the X website is against X rules and can lock the signed-in account. '
           'This browser is one account you sign into yourself. AIME stops on a login, a code, a captcha, or a warning. '
           'Posts stay drafts until you click Publish, unless you turn auto-post on. The official API is the supported path.')

EXTRACT_JS = r"""
(() => {
  const href = location.href
  const title = document.title || ''
  const body = (document.body && document.body.innerText || '').slice(0, 4000)
  const cells = [...document.querySelectorAll('[data-testid="UserCell"]')].slice(0, 12).map(c => {
    // The handle comes from the cell's own profile link (the avatar link, which the name repeats), never from
    // a link inside the bio text, which the account owner writes and can point at anyone.
    const own = a => !a.closest('[data-testid="UserDescription"], [data-testid="userDescription"]')
    const linkUser = a => ((a.getAttribute('href') || '').match(/^\/([A-Za-z0-9_]{1,15})$/) || [])[1] || ''
    const avatar = c.querySelector('[data-testid^="UserAvatar-Container-"] a[href]')
    const counts = {}
    for (const a of c.querySelectorAll('a[href]')) { const u = own(a) && linkUser(a); if (u) counts[u] = (counts[u] || 0) + 1 }
    const handle = (avatar && own(avatar) && linkUser(avatar)) || Object.keys(counts).find(u => counts[u] >= 2) || ''
    return { username: handle, text: (c.innerText || '').slice(0, 400) }
  })
  const name = document.querySelector('[data-testid="UserName"]')
  const desc = document.querySelector('[data-testid="UserDescription"]')
  const joined = document.querySelector('[data-testid="UserJoinDate"]')
  const nameText = name ? name.innerText : ''
  // The handle comes from the address. The name text is written by the account owner and can hold any @name.
  const handle = (location.pathname.match(/^\/([A-Za-z0-9_]{1,15})\/?$/) || [])[1] || ''
  return { href, title, body, cells, profile: { username: handle, displayName: nameText.slice(0, 80), bio: desc ? desc.innerText.slice(0, 500) : '', joined: joined ? joined.innerText.slice(0, 80) : '', incomplete: !handle } }
})()
"""


def _api(base, method, path, body=None, timeout=30, confirm=False):
    data = None if body is None else json.dumps(body).encode()
    from localapi import auth_headers
    headers = auth_headers({'content-type': 'application/json'})
    if confirm:
        headers['x-aime-confirmed'] = 'yes'
    req = urllib.request.Request(base + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b'null')
    except urllib.error.HTTPError as e:
        raw = e.read().decode('utf-8', 'replace')
        try: msg = json.loads(raw).get('error') or raw
        except Exception: msg = raw or str(e)
        raise RuntimeError(str(msg)[:300]) from None


class XPage(QWidget):
    def __init__(self, api_base, cfg_dir, bg, request=None):
        super().__init__()
        self.api_base, self.cfg_dir, self.bg = api_base.rstrip('/'), cfg_dir, bg
        self.request = request or (lambda method, path, body=None, timeout=30: _api(self.api_base, method, path, body, timeout))
        self.scanning = False
        self.depth = 1
        self.accounts = []
        self.drafts = []
        self.view = None
        self._arm = None
        self._build()
        QTimer.singleShot(400, self.refresh)

    def _build(self):
        root = QVBoxLayout(self)
        warn = QLabel(WARNING); warn.setWordWrap(True); warn.setTextFormat(Qt.TextFormat.PlainText); root.addWidget(warn)
        split = QSplitter(); root.addWidget(split, 1)
        left = QWidget(); form = QVBoxLayout(left)
        api = QGroupBox('Official API (one token per account)')
        af = QFormLayout(api)
        self.client = QLineEdit(); self.secret = QLineEdit(); self.secret.setEchoMode(QLineEdit.EchoMode.Password)
        self.secret.setPlaceholderText('leave blank to keep the saved secret')
        cap = QHBoxLayout(); self.cap = QDoubleSpinBox(); self.cap.setRange(0, 10000); self.cap.setDecimals(2); self.cap.setPrefix('$'); self.spent = QLabel('spent $0.000')
        cap.addWidget(self.cap); cap.addWidget(self.spent); capw = QWidget(); capw.setLayout(cap)
        from sectionresize import VerticalSection
        self.acct = QListWidget(); self.acct_section = VerticalSection('x.accounts', self.acct, 140, label='Accounts')
        self.text = QPlainTextEdit(); self.text.setPlaceholderText('Post, or one line per thread post')
        self.text_section = VerticalSection('x.compose', self.text, 120, label='Post text')
        self.reply_to = QLineEdit(); self.reply_to.setPlaceholderText('reply to post id')
        self.target = QLineEdit(); self.target.setPlaceholderText('username or user id')
        self.prices = QLabel('Prices load from the local API.'); self.prices.setWordWrap(True); self.prices.setTextFormat(Qt.TextFormat.PlainText)
        af.addRow('App client id', self.client); af.addRow('App secret', self.secret); af.addRow('Spend cap', capw); af.addRow('Accounts', self.acct_section)
        af.addRow(self.prices); af.addRow(self.text_section); af.addRow('Reply to', self.reply_to); af.addRow('To', self.target)
        from PyQt6.QtWidgets import QGridLayout
        grid = QGridLayout()
        actions = (('Save app', self.save_app), ('Connect account', self.connect), ('Post', lambda: self._act('post')), ('Reply', lambda: self._act('reply')), ('Thread', lambda: self._act('thread')), ('DM', lambda: self._act('dm')), ('Block', lambda: self._act('block')), ('Mute', lambda: self._act('mute')), ('Mentions', lambda: self._act('mentions')), ('Followers', lambda: self._act('followers')))
        for i, (label, fn) in enumerate(actions):
            b = QPushButton(label); b.clicked.connect(fn); b.setMinimumWidth(0); grid.addWidget(b, i // 3, i % 3)
        af.addRow(grid); form.addWidget(api)
        br = QGroupBox('Browser mode (no API charge)')
        bv = QVBoxLayout(br)
        self.auto = QCheckBox('Auto-post drafted warnings (off until you turn this on)')
        self.views = QSpinBox(); self.views.setRange(1, 200); self.views.setValue(40)
        self.blocks = QSpinBox(); self.blocks.setRange(1, 100); self.blocks.setValue(15)
        self.quiet = QLineEdit('23:00-07:00')
        hv = QHBoxLayout(); hv.addWidget(QLabel('Profile views / day')); hv.addWidget(self.views); hv.addWidget(QLabel('Blocks / day')); hv.addWidget(self.blocks)
        bv.addWidget(self.auto); bv.addLayout(hv); bv.addWidget(self.quiet)
        brow = QHBoxLayout()
        for label, fn in (('Save limits', self.save_limits), ('Start scan', self.start_scan), ('Stop', self.stop_scan), ('Resume after I sign in', self.resume), ('Publish draft', self.publish)):
            b = QPushButton(label); b.clicked.connect(fn); brow.addWidget(b)
        bv.addLayout(brow)
        self.drafts_box = QListWidget(); self.drafts_section = VerticalSection('x.drafts', self.drafts_box, 140, label='Drafts'); bv.addWidget(self.drafts_section)
        form.addWidget(br)
        self.log = QPlainTextEdit(); self.log.setReadOnly(True); self.log.setPlaceholderText('Activity log')
        self.log_section = VerticalSection('x.log', self.log, 180, label='Activity log'); form.addWidget(self.log_section)
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff); scroll.setWidget(left); left.setMinimumWidth(0)
        self._split = split
        split.addWidget(scroll)
        self.stage = QVBoxLayout(); holder = QWidget(); holder.setLayout(self.stage); holder.setMinimumWidth(0); split.addWidget(holder)
        self._browser_mounted = False

    def showEvent(self, ev):
        super().showEvent(ev)
        # Chromium in a hidden tab sits at about one core even when the chat is idle.
        if not self._browser_mounted:
            self._browser_mounted = True
            self._mount_browser()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if not hasattr(self, '_split'): return
        want = Qt.Orientation.Vertical if self.width() < 980 else Qt.Orientation.Horizontal
        if self._split.orientation() != want: self._split.setOrientation(want)

    def _mount_browser(self):
        if os.environ.get('QT_QPA_PLATFORM') == 'offscreen' or os.environ.get('AIME_X_NO_BROWSER') == '1':
            self.stage.addWidget(QLabel('Browser preview is off in this session. The scan rules still run through the local API.'))
            return
        if os.path.exists('/.flatpak-info') or os.environ.get('AIME_FLATPAK') == '1':
            os.environ.setdefault('QTWEBENGINE_DISABLE_SANDBOX', '1')
        try:
            from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
            from PyQt6.QtWebEngineWidgets import QWebEngineView
            store = os.path.join(self.cfg_dir, 'x-browser-profile')
            os.makedirs(store, exist_ok=True)
            profile = QWebEngineProfile('aime-x', self)
            profile.setPersistentStoragePath(store)
            profile.setCachePath(os.path.join(store, 'cache'))
            profile.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies)
            self.view = QWebEngineView(self)
            self.view.setPage(_make_page(QWebEnginePage)(profile, self.view, self))
            self.view.loadFinished.connect(self._loaded)
            self.stage.addWidget(self.view)
            self.view.setUrl(QUrl('https://x.com'))
        except Exception:
            self.view = None
            note = QLabel('The embedded browser engine is not installed in this build. Use the official API path on the left. A build that includes the engine shows the signed-in profile here.')
            note.setWordWrap(True); note.setTextFormat(Qt.TextFormat.PlainText); self.stage.addWidget(note)

    def refresh(self):
        def go():
            return {'prices': self.request('GET', '/api/x/prices'), 'spend': self.request('GET', '/api/x/spend'), 'app': self.request('GET', '/api/x/app'), 'accounts': self.request('GET', '/api/x/accounts'), 'browser': self.request('GET', '/api/x/browser')}
        self.bg(go, self._shown)

    def _shown(self, res, err):
        if err or not isinstance(res, dict): return
        prices, spend, app, accounts, browser = res.get('prices'), res.get('spend'), res.get('app'), res.get('accounts'), res.get('browser')
        if isinstance(prices, dict) and prices:
            bits = [f"{k.replace('_', ' ')} ${v:.3f}" for k, v in prices.items()]
            self.prices.setText('Estimated prices: ' + ', '.join(bits))
        if isinstance(spend, dict):
            self.spent.setText(f"spent ${float(spend.get('spentUsd') or 0):.3f}")
            if not self.cap.hasFocus(): self.cap.setValue(float(spend.get('capUsd') or 0))
        if isinstance(app, dict) and app.get('clientId') and not self.client.hasFocus(): self.client.setText(app.get('clientId') or '')
        if isinstance(accounts, dict):
            self.accounts = accounts.get('accounts') or []
            sel = self.acct.currentRow()
            self.acct.clear()
            for a in self.accounts:
                label = a.get('label') or a.get('username') or a.get('id')
                self.acct.addItem('@' + a.get('username') if a.get('username') else str(label))
            if self.accounts: self.acct.setCurrentRow(sel if 0 <= sel < len(self.accounts) else 0)
        if isinstance(browser, dict): self._browser(browser)

    def _browser(self, browser):
        self.drafts = browser.get('drafts') or []
        self.drafts_box.clear()
        for d in self.drafts: self.drafts_box.addItem(f"{d.get('status')} @{d.get('username')} {d.get('score')}")
        settings = browser.get('settings') or {}
        if not self.auto.hasFocus(): self.auto.setChecked(bool(settings.get('autoPost')))
        lines = []
        if browser.get('needsHuman'): lines.append(browser['needsHuman'])
        lines.append(f"phase {browser.get('phase')} · views {browser.get('viewsToday')} · blocks {browser.get('blocksToday')} · queued {browser.get('queued')}")
        for row in browser.get('log') or []: lines.append(f"{row.get('t', '')} {row.get('kind', '')} {row.get('username', '')} {row.get('detail', '')}".strip())
        self.log.setPlainText('\n'.join(lines))

    def _account(self):
        i = self.acct.currentRow()
        if i < 0 or i >= len(self.accounts): raise RuntimeError('Connect an account first.')
        return self.accounts[i]['id']

    def save_app(self):
        body = {'clientId': self.client.text().strip()}
        if self.secret.text(): body['clientSecret'] = self.secret.text()
        if QMessageBox.question(self, 'X app credentials', 'Save this X app id and secret on this computer?') != QMessageBox.StandardButton.Yes:
            return
        def done(res, err):
            self.secret.clear()
            self.log.appendPlainText(str(err) if err else 'App saved. The secret stays in the encrypted store.')
            self.refresh()
        self.bg(lambda: self.request('POST', '/api/x/app', body, confirm=True), done)

    def connect(self):
        if QMessageBox.question(self, 'X spend cap', 'Set the spend cap to $%s and start the X sign-in?' % self.cap.value()) != QMessageBox.StandardButton.Yes:
            return
        def go():
            self.request('POST', '/api/x/spend', {'capUsd': self.cap.value()}, confirm=True)
            return self.request('POST', '/api/x/oauth/start', {})
        def done(res, err):
            if err or not isinstance(res, dict):
                self.log.appendPlainText(str(err or 'Could not start the connection.')); return
            QDesktopServices.openUrl(QUrl(res.get('url') or ''))
            self.log.appendPlainText('Sign in in the browser window. The token is stored for that account only.')
            QTimer.singleShot(4000, self.refresh)
        self.bg(go, done)

    def _act(self, kind):
        try: account = self._account()
        except Exception as e:
            self.log.appendPlainText(str(e)); return
        text = self.text.toPlainText().strip()
        body = {'accountId': account}
        quote = {'kind': kind, 'accountId': account}
        if kind == 'post':
            body['text'] = text; quote['text'] = text
        elif kind == 'reply':
            body.update(text=text, inReplyTo=self.reply_to.text().strip()); quote.update(text=text)
        elif kind == 'thread':
            posts = [ln for ln in text.splitlines() if ln.strip()]
            body['posts'] = posts; quote['posts'] = posts
        elif kind == 'dm':
            body.update(to=self.target.text().strip(), text=text); quote.update(to=body['to'], text=text)
        elif kind in ('block', 'mute'):
            body['targetId'] = self.target.text().strip(); quote['targetId'] = body['targetId']
        elif kind == 'followers':
            body['username'] = self.target.text().strip(); quote['username'] = body['username']
        def ask(res, err):
            if err or not isinstance(res, dict):
                self.log.appendPlainText(str(err or 'No estimate.')); return
            cost = float(res.get('estimateUsd') or 0)
            if QMessageBox.question(self, 'X API cost', f"This {kind} on the selected account is estimated at ${cost:.3f}. Spent ${float(res.get('spentUsd') or 0):.3f} of ${float(res.get('capUsd') or 0):.3f}. Send it?") != QMessageBox.StandardButton.Yes:
                return
            who = urllib.parse.quote(self.target.text().strip())
            path = {'post': '/api/x/post', 'reply': '/api/x/reply', 'thread': '/api/x/thread', 'dm': '/api/x/dm', 'block': '/api/x/block', 'mute': '/api/x/mute', 'mentions': '/api/x/mentions?accountId=' + urllib.parse.quote(account), 'followers': '/api/x/followers?accountId=' + urllib.parse.quote(account) + '&username=' + who}[kind]
            method = 'GET' if kind in ('mentions', 'followers') else 'POST'
            def done(out, e2):
                self.log.appendPlainText(str(e2) if e2 else json.dumps(out)[:500])
                self.refresh()
            self.bg(lambda: self.request(method, path, None if method == 'GET' else body, confirm=True), done)
        self.bg(lambda: self.request('POST', '/api/x/estimate', quote), ask)

    def save_limits(self):
        parts = self.quiet.text().split('-')
        body = {'autoPost': self.auto.isChecked(), 'profileViewsPerDay': self.views.value(), 'blocksPerDay': self.blocks.value()}
        if len(parts) == 2: body['quietStart'], body['quietEnd'] = parts[0].strip(), parts[1].strip()
        if QMessageBox.question(self, 'X browser limits', 'Save these X browser limits?') != QMessageBox.StandardButton.Yes:
            return
        self.bg(lambda: self.request('POST', '/api/x/browser/settings', body, confirm=True), lambda res, err: self.log.appendPlainText(str(err) if err else 'Limits saved. Auto-post is ' + ('on.' if self.auto.isChecked() else 'off.')))

    def start_scan(self):
        if self.view is None:
            self.log.appendPlainText('The embedded browser is not available here.'); return
        self.scanning = True
        self.depth = 1
        self.log.appendPlainText('Scan started. It reads the followers page you have open, then those profiles, at a human pace.')
        self.step()

    def stop_scan(self):
        self.scanning = False
        self.log.appendPlainText('Scan stopped.')

    def resume(self):
        def done(res, err):
            if err: self.log.appendPlainText(str(err)); return
            self.scanning = True
            self.step()
        self.bg(lambda: self.request('POST', '/api/x/browser/resume', {}), done)

    def step(self):
        if not self.scanning or self.view is None: return
        self.view.page().runJavaScript(EXTRACT_JS, self._extracted)

    def _extracted(self, data):
        if not self.scanning: return
        data = data or {}
        body = {'url': data.get('href') or '', 'title': data.get('title') or '', 'text': data.get('body') or '', 'cells': data.get('cells') or [], 'profile': (data.get('profile') or {}), 'depth': self.depth}
        self.bg(lambda: self.request('POST', '/api/x/browser/observe', body), self._actions)

    def _actions(self, res, err):
        if not self.scanning: return
        if err or not isinstance(res, dict):
            self.scanning = False; self.log.appendPlainText(str(err or 'Scan failed.')); return
        self._browser(res)
        actions = res.get('actions') or []
        wait = 8000
        for a in actions:
            if a.get('type') == 'wait': wait = int(a.get('ms') or wait)
        for a in actions:
            if a.get('type') == 'wait': continue
            elif a.get('type') in ('handoff', 'stop'):
                self.scanning = False
                self.log.appendPlainText(a.get('reason') or 'Stopped.')
                return
            elif a.get('type') == 'open':
                self.depth = int(a.get('depth') or 1)
                QTimer.singleShot(wait, lambda url=a.get('url'): self.view and self.view.setUrl(QUrl(url)))
                return
            elif a.get('type') == 'scroll':
                self.view.page().runJavaScript('window.scrollBy(0, Math.max(400, window.innerHeight * 0.8))')
                QTimer.singleShot(wait, self.step)
                return
            elif a.get('type') == 'block':
                QTimer.singleShot(wait, lambda name=a.get('username'): self._block(name))
                return
            elif a.get('type') == 'publish' and a.get('clickPost'):
                self._compose(a.get('text') or '', True)
                return
        QTimer.singleShot(wait, self.step)

    def _block(self, username):
        if not self.scanning or self.view is None: return
        js = """
        (() => {
          const more = document.querySelector('[data-testid="userActions"]') || document.querySelector('[aria-label="More"]')
          if (more) more.click()
          const item = [...document.querySelectorAll('[role="menuitem"]')].find(n => /^block\\b/i.test((n.innerText || '').trim()))
          if (!item) return false
          item.click()
          return true
        })()
        """
        def opened(ok):
            if not ok:
                self.bg(lambda: self.request('POST', '/api/x/browser/observe', {'blockFailed': True, 'url': 'https://x.com/' + (username or '')}), self._actions)
                return
            def confirm(done):
                self.view.page().runJavaScript("""(() => { const b = [...document.querySelectorAll('[data-testid="confirmationSheetConfirm"], button')].find(n => /^block$/i.test((n.innerText || '').trim())); if (b) b.click(); return !!b })()""")
                QTimer.singleShot(1200, lambda: self._advance())
            QTimer.singleShot(700, lambda: confirm(True))
        self.view.page().runJavaScript(js, opened)

    def _advance(self):
        if not self.scanning: return
        self.bg(lambda: self.request('POST', '/api/x/browser/observe', {'advance': True}), self._actions)

    def publish(self):
        row = self.drafts_box.currentRow()
        if row < 0 or row >= len(self.drafts):
            self.log.appendPlainText('Select a draft first.'); return
        draft = self.drafts[row]
        if QMessageBox.question(self, 'Publish', 'This puts the draft in the X composer. AIME does not press Post unless auto-post is on.') != QMessageBox.StandardButton.Yes:
            return
        def done(res, err):
            if err or not isinstance(res, dict):
                self.log.appendPlainText(str(err or 'Not published.')); return
            self._compose(res.get('text') or '', bool(res.get('clickPost')))
        self.bg(lambda: self.request('POST', '/api/x/browser/publish', {'draftId': draft.get('id'), 'confirm': True}, confirm=True), done)

    def _compose(self, text, click):
        if self.view is None:
            self.log.appendPlainText(text); return
        self._arm = {'text': text, 'click': click}
        self.view.setUrl(QUrl('https://x.com/compose/post'))

    def _loaded(self, ok):
        if not self._arm:
            if not self.scanning: return
            if not ok:
                self.scanning = False
                self.log.appendPlainText('The page did not load. The scan is stopped.')
                return
            QTimer.singleShot(800, self.step)
            return
        if not ok:
            self._arm = None
            self.log.appendPlainText('The composer did not load.')
            return
        arm, self._arm = self._arm, None
        payload = json.dumps(arm['text'])
        click = 'true' if arm['click'] else 'false'
        js = f"""(() => {{
          const text = {payload};
          const box = document.querySelector('[data-testid="tweetTextarea_0"]') || document.querySelector('[role="textbox"]')
          if (!box) return false
          box.focus()
          document.execCommand('insertText', false, text)
          if ({click}) {{ const b = document.querySelector('[data-testid="tweetButton"]'); if (b) b.click() }}
          return true
        }})()"""
        def placed(done):
            if arm['click']: self.log.appendPlainText('Auto-post sent the draft.' if done else 'Could not reach the composer.')
            else: self.log.appendPlainText('Draft is in the composer. Press Post on X yourself.' if done else 'Open the composer and paste the draft from the log.\n' + arm['text'])
        QTimer.singleShot(1200, lambda: self.view and self.view.page().runJavaScript(js, placed))


def _make_page(base):
    class Page(base):
        def __init__(self, profile, parent, host):
            super().__init__(profile, parent); self.host = host
        def acceptNavigationRequest(self, url, nav_type, is_main):
            if not is_main: return True
            host = url.host().lower()
            if url.scheme() in ('about', 'data') or host in ('x.com', 'mobile.x.com', 'twitter.com') or host.endswith('.x.com') or host.endswith('.twimg.com'):
                return True
            self.host.scanning = False
            self.host.log.appendPlainText('The page tried to leave X. The scan is stopped.')
            return False
    return Page
