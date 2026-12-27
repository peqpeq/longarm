"""Look and small building blocks shared by the sections of the desktop app."""
import subprocess

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from remote import config

STYLE = """
QWidget { background: #141119; color: #EDEAF5; font-size: 14px; }
QLabel#muted { color: #8A8699; }
QLabel#section { color: #7C4DFF; font-weight: 700; margin-top: 14px; }
QPushButton, QLineEdit, QComboBox { border: 1.5px solid rgba(237,234,245,60); border-radius: 12px; padding: 8px 14px; }
QPushButton:hover, QLineEdit:focus, QComboBox:hover { border-color: #7C4DFF; }
QPushButton#primary { background: #7C4DFF; border-color: #7C4DFF; font-weight: 600; }
QCheckBox { spacing: 10px; padding: 3px 0; }
QCheckBox::indicator { width: 16px; height: 16px; border: 1.5px solid rgba(237,234,245,90); border-radius: 5px; }
QCheckBox::indicator:checked { background: #7C4DFF; border-color: #7C4DFF; }
QScrollArea { border: none; }
QScrollBar:vertical { width: 8px; background: transparent; }
QScrollBar::handle:vertical { background: rgba(237,234,245,60); border-radius: 4px; min-height: 30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical, QScrollBar::add-page:vertical,
QScrollBar::sub-page:vertical { height: 0; background: none; }
"""


def run(*command):
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=15).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def store(key, value):
    values = config.settings()
    values[key] = value
    config.save(values)


class Section(QWidget):
    """A titled block of the window."""

    def __init__(self, title):
        super().__init__()
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(0, 0, 0, 0)
        self.label(title, "section")

    def label(self, text, name=""):
        label = QLabel(text)
        label.setObjectName(name)
        label.setWordWrap(True)
        self.column.addWidget(label)
        return label

    def buttons(self, *buttons):
        row = QHBoxLayout()
        made = []
        for text, action in buttons:
            button = QPushButton(text)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _, action=action: action())
            row.addWidget(button)
            made.append(button)
        self.column.addLayout(row)
        return made

    def field(self, caption, value, changed, hint=""):
        self.label(caption, "muted")
        field = QLineEdit(value)
        field.setPlaceholderText(hint)
        field.editingFinished.connect(lambda: changed(field.text().strip()))
        self.column.addWidget(field)
        return field
