"""Shared look for the Cyberdeck OS Version 1.0 apps (Control Panel, I came from Windows).

Neon cyan #00cff0 and orange #f39a1e on near-black, large touch targets (>= 96 px).
"""
import os
import shutil
import subprocess

CYAN = "#00cff0"
ORANGE = "#f39a1e"
BG = "#0b0f14"
PANEL = "#121922"
TEXT = "#e8f6fa"

STYLE = f"""
QWidget {{ background: {BG}; color: {TEXT}; font-size: 15pt; }}
QLabel#title {{ color: {CYAN}; font-size: 24pt; font-weight: bold; }}
QLabel#subtitle {{ color: {ORANGE}; font-size: 13pt; }}
QLabel#section {{ color: {ORANGE}; font-size: 16pt; font-weight: bold; padding-top: 8px; }}
QPushButton {{
    background: {PANEL}; color: {TEXT}; border: 2px solid {CYAN}; border-radius: 14px;
    min-height: 96px; min-width: 170px; padding: 8px; font-size: 14pt;
}}
QPushButton:hover, QPushButton:focus {{ border-color: {ORANGE}; color: {ORANGE}; }}
QPushButton:pressed {{ background: {ORANGE}; color: {BG}; }}
QPushButton:disabled {{ border-color: #33414d; color: #5d6b77; }}
QPushButton#primary {{ background: {CYAN}; color: {BG}; font-weight: bold; }}
QPushButton#primary:pressed {{ background: {ORANGE}; }}
QCheckBox {{ spacing: 14px; min-height: 56px; font-size: 14pt; }}
QCheckBox::indicator {{ width: 34px; height: 34px; border: 2px solid {CYAN}; border-radius: 6px; }}
QCheckBox::indicator:checked {{ background: {CYAN}; }}
QScrollArea {{ border: none; }}
"""


def which(cmd):
    """First word of a command line is on PATH (or an absolute executable)."""
    first = cmd.split()[0]
    if os.path.isabs(first):
        return os.access(first, os.X_OK)
    return shutil.which(first) is not None


def launch(cmd):
    """Start a command detached from this window. Returns False when it cannot start."""
    try:
        subprocess.Popen(["/bin/sh", "-c", cmd], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except OSError:
        return False
