"""AIME 2.8.0: make tables, lists and labels copyable (select text; right-click Copy row / Copy name / Copy all)."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication, QLabel, QMenu, QTableWidget, QListWidget, QTreeWidget, QStatusBar


def _copy(t): QApplication.clipboard().setText(str(t or ''))


def table_rows(t, rows):
    out = []
    for r in rows:
        cells = []
        for c in range(t.columnCount()):
            it = t.item(r, c)
            if it and it.text(): cells.append(it.text())
        out.append('\t'.join(cells))
    return out


def name_of(t, r):
    for c in range(t.columnCount()):
        it = t.item(r, c)
        if it and it.text().strip(): return it.text()
    return ''


def _table_menu(t, pos):
    r = t.rowAt(pos.y()); m = QMenu(t)
    sel = sorted({i.row() for i in t.selectedIndexes()}) or ([r] if r >= 0 else [])
    if r >= 0:
        m.addAction('Copy name', lambda: _copy(name_of(t, r)))
        m.addAction('Copy row', lambda: _copy('\n'.join(table_rows(t, sel))))
    m.addAction('Copy all', lambda: _copy('\n'.join(table_rows(t, range(t.rowCount())))))
    m.exec(t.viewport().mapToGlobal(pos))


def _list_menu(w, pos):
    m = QMenu(w); it = w.itemAt(pos)
    if it is not None: m.addAction('Copy', lambda: _copy(it.text() if isinstance(w, QListWidget) else '\t'.join(it.text(c) for c in range(w.columnCount()))))
    m.exec(w.viewport().mapToGlobal(pos))


def install(root):
    for t in root.findChildren(QTableWidget):
        if t.property('aimeCopy'): continue
        t.setProperty('aimeCopy', True); t.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu); t.customContextMenuRequested.connect(lambda pos, t=t: _table_menu(t, pos))
    for w in root.findChildren(QListWidget) + root.findChildren(QTreeWidget):
        if w.property('aimeCopy') or w.contextMenuPolicy() == Qt.ContextMenuPolicy.CustomContextMenu: continue
        w.setProperty('aimeCopy', True); w.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu); w.customContextMenuRequested.connect(lambda pos, w=w: _list_menu(w, pos))
    for l in root.findChildren(QLabel):
        if l.openExternalLinks() or l.textInteractionFlags() & Qt.TextInteractionFlag.LinksAccessibleByMouse: l.setTextInteractionFlags(l.textInteractionFlags() | Qt.TextInteractionFlag.TextSelectableByMouse)
        elif l.pixmap() is None or l.pixmap().isNull(): l.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
