"""Shared About + Why It's Free pieces for Cyberdeck OS 2.0.2 apps.

Replaces Donate/Contribute elements with one short sentence linking
https://www.veteranprepper.org/p/why-its-free.html and a small bottom-right
"Why it's free" button.
"""
import subprocess
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

WHY_FREE_URL = "https://www.veteranprepper.org/p/why-its-free.html"
DONATE_URL = WHY_FREE_URL
SITE_URL = "https://www.veteranprepper.org"


def open_url(url):
    try:
        subprocess.Popen(["xdg-open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


def donate_box(parent, app_name="Cyberdeck OS"):
    """One short sentence linking why-its-free.html (keeps function name for compatibility)."""
    w = QWidget(parent)
    v = QVBoxLayout(w)
    v.setContentsMargins(0, 8, 0, 8)
    lbl = QLabel(
        '<p style="font-size:11pt; line-height:1.5;">%s is free and open source — '
        '<a href="%s">read why it\'s free</a>.</p>' % (app_name, WHY_FREE_URL)
    )
    lbl.setWordWrap(True)
    lbl.setTextFormat(Qt.TextFormat.RichText)
    lbl.setOpenExternalLinks(True)
    lbl.setAlignment(Qt.AlignmentFlag.AlignLeft)
    v.addWidget(lbl)
    return w


def add_corner_donate(main_window, on_click=None):
    """Small bottom-right 'Why it's free' button in the status bar."""
    sb = QPushButton("Why it's free")
    sb.setObjectName("cornerWhyFree")
    sb.setStyleSheet(
        "QPushButton { font-size: 9pt; padding: 2px 8px; border-radius: 4px; "
        "min-height: 0px; min-width: 0px; }"
    )
    sb.clicked.connect(lambda _=False: open_url(WHY_FREE_URL))
    main_window.statusBar().addPermanentWidget(sb)
    return sb
