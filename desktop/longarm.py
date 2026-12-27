#!/usr/bin/env python3
"""longarm desktop app: two views, statistics with quick buttons and the settings."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "server"))

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFont, QFontDatabase, QIcon, QPixmap
from PyQt6.QtWidgets import (QApplication, QButtonGroup, QHBoxLayout, QLabel, QPushButton, QStackedWidget, QVBoxLayout,
                             QWidget)

import preferences, system
from overview import Chats, Quick, Spending
from widgets import STYLE, page

VIEWS = ("Статистика", "Настройки")


def header():
    """The mark and the lettering, as on top of the phone app."""
    row = QHBoxLayout()
    row.addStretch()
    mark = QLabel()
    mark.setPixmap(QIcon(str(ROOT / "art/logo.svg")).pixmap(36, 36))
    word = QLabel()
    word.setPixmap(QPixmap(str(ROOT / "app/res/drawable-nodpi/wordmark.png")).scaledToHeight(
        24, Qt.TransformationMode.SmoothTransformation))
    row.addWidget(mark)
    row.addWidget(word)
    row.addStretch()
    return row


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("longarm")
        self.setWindowIcon(QIcon(str(ROOT / "art/logo.svg")))
        self.live = [Quick(), Spending(), Chats()]
        settings = preferences.sections()
        self.live.append(settings[-1])
        self.stack = QStackedWidget()
        self.stack.addWidget(page(*self.live[:3]))
        self.stack.addWidget(page(*settings))
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 14, 0, 10)
        outer.addLayout(header())
        outer.addWidget(self.stack, 1)
        tabs = QHBoxLayout()
        tabs.setContentsMargins(16, 0, 16, 0)
        group = QButtonGroup(self)
        self.tabs = []
        for n, name in enumerate(VIEWS):
            tab = QPushButton(name)
            tab.setObjectName("tab")
            tab.setCheckable(True)
            tab.setCursor(Qt.CursorShape.PointingHandCursor)
            tab.clicked.connect(lambda _, n=n: self.open(n))
            group.addButton(tab)
            tabs.addWidget(tab)
            self.tabs.append(tab)
        outer.addLayout(tabs)
        self.open(0)
        self.resize(520, 860)
        self.refresh()
        timer = QTimer(self)
        timer.timeout.connect(self.refresh)
        timer.start(3000)

    def open(self, n):
        self.stack.setCurrentIndex(n)
        self.tabs[n].setChecked(True)

    def refresh(self):
        for section in self.live:
            section.refresh()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("longarm")
    app.setDesktopFileName("longarm")
    family = QFontDatabase.addApplicationFont(str(ROOT / "app/res/font/inter.ttf"))
    if family >= 0:
        app.setFont(QFont(QFontDatabase.applicationFontFamilies(family)[0]))
    app.setStyleSheet(STYLE)
    shot = sys.argv[1] == "--screenshot" if len(sys.argv) > 2 else False     # used for the README
    if not shot:
        system.first_run()
    window = Window()
    window.show()
    if shot:
        def capture():
            for n, path in enumerate(sys.argv[2:4]):
                window.open(n)
                window.resize(520, max(window.stack.currentWidget().widget().sizeHint().height() + 120, 640))
                app.processEvents()
                window.grab().save(path)
            app.quit()
        QTimer.singleShot(800, capture)
    app.exec()


if __name__ == "__main__":
    main()
