"""The setup window. Each privileged step asks for the password unless remembered locally."""
from __future__ import annotations

from PyQt6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QLabel, QMessageBox, QVBoxLayout

import firstrun

VERBS = {
    'helper': None,
    'zram': 'setup-zram',
    'ollama': 'install-ollama',
}


def offer(parent, run_verb):
    """Show the steps that are still missing. run_verb(verb) returns (code, output)."""
    report = firstrun.collect()
    box = QDialog(parent)
    box.setWindowTitle('Set up this computer')
    layout = QVBoxLayout(box)
    intro = QLabel(
        'AIME can set up what it needs on this computer. '
        'Each step asks for your password. A remembered password, if you turned that on, '
        'is kept in memory only and is used only for these allowlisted steps.'
    )
    intro.setWordWrap(True)
    layout.addWidget(intro)
    if report.get('manager'):
        layout.addWidget(QLabel('Package manager: %s' % report['manager']))
    else:
        note = QLabel('This distro\'s package manager was not recognized. The steps that need a package will say so.')
        note.setWordWrap(True)
        layout.addWidget(note)
    if not report['polkit']:
        guide = QLabel(report['polkitGuidance'])
        guide.setWordWrap(True)
        layout.addWidget(guide)
    checks = []
    for step in report['steps']:
        if step['id'] == 'firewall':
            text = QLabel(step['text'])
            text.setWordWrap(True)
            layout.addWidget(text)
            continue
        item = QCheckBox(step['title'])
        item.setChecked(True)
        item.setEnabled(report['polkit'])
        checks.append((item, step['id']))
        layout.addWidget(item)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    buttons.button(QDialogButtonBox.StandardButton.Ok).setText('Set up')
    buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(report['polkit'] and any(step['id'] != 'firewall' for step in report['steps']))
    buttons.accepted.connect(box.accept)
    buttons.rejected.connect(box.reject)
    layout.addWidget(buttons)
    if box.exec() != QDialog.DialogCode.Accepted:
        return
    lines = []
    for item, step_id in checks:
        if not item.isChecked():
            continue
        verb = VERBS.get(step_id)
        if step_id == 'helper':
            code, out = run_verb('helper')
        elif verb:
            code, out = run_verb(verb)
        else:
            continue
        lines.append('%s: %s' % (step_id, 'ok' if code == 0 else 'exit %s' % code))
        if out:
            lines.append(out.strip())
    if lines:
        QMessageBox.information(parent, 'AIME', '\n'.join(lines)[:1500])
