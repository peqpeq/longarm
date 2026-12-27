#!/usr/bin/env python3
"""longarm desktop app: two views, statistics with quick buttons and the settings."""
import os, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "server"))

from PyQt6.QtCore import QByteArray, QSize, Qt, QTimer
from PyQt6.QtGui import QFont, QFontDatabase, QIcon, QPixmap
from PyQt6.QtSvgWidgets import QSvgWidget
from PyQt6.QtWidgets import (QFrame, QApplication, QButtonGroup, QHBoxLayout, QPushButton, QStackedWidget, QVBoxLayout,
                             QWidget)

import preferences, system, tailscale, tray
from banner import Banner
from devices_view import Devices
from overview import Chats, Models, Quick, Spending
from limits_view import Limits
from phone import AddPhone
from join import Join
from remote_view import RemoteView
from remote import net, outbox
from remote import i18n
from remote.i18n import t
from tailscale import TailscaleHelp
from remote import config
from widgets import page_of, STYLE, Weights, icon, label, page

VIEWS = (("stats", "Statistics"), ("settings", "Settings"))


class Sidebar(QWidget):
    """The logo, the lettering of the banner, the two views and the state of the service."""

    def __init__(self, open_view, open_computer):
        super().__init__()
        self.setObjectName("side")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setFixedWidth(232)
        column = QVBoxLayout(self)
        column.setContentsMargins(18, 26, 18, 20)
        mark = QSvgWidget()
        # the drawing without its dark rectangle, so that it sits on the sidebar
        mark.load(QByteArray(re.sub("<rect id=\"background\"[^>]*/>", "", (ROOT / "art/logo.svg").read_text()).encode()))
        mark.setStyleSheet("background: transparent;")
        mark.setFixedSize(150, 103)
        column.addWidget(mark, alignment=Qt.AlignmentFlag.AlignHCenter)
        word = label()
        word.setPixmap(QPixmap(str(ROOT / "app/res/drawable-nodpi/wordmark.png")).scaledToWidth(
            170, Qt.TransformationMode.SmoothTransformation))
        column.addWidget(word, alignment=Qt.AlignmentFlag.AlignHCenter)
        slogan = label("Your PC. Within reach.", "muted")
        slogan.setWordWrap(False)
        column.addWidget(slogan, alignment=Qt.AlignmentFlag.AlignHCenter)
        column.addSpacing(34)
        self.group = group = QButtonGroup(self)
        self.tabs = []
        for n, (picture, name) in enumerate(VIEWS):
            tab = QPushButton("  " + t(name))
            tab.setObjectName("tab")
            tab.setIcon(icon(picture))
            tab.setIconSize(QSize(18, 18))
            tab.setCheckable(True)
            tab.setCursor(Qt.CursorShape.PointingHandCursor)
            tab.clicked.connect(lambda _, n=n: open_view(n))
            group.addButton(tab)
            column.addWidget(tab)
            self.tabs.append(tab)
        column.addSpacing(18)
        self.devices = Devices(open_computer)
        column.addWidget(self.devices)
        column.addStretch()
        self.plate = QFrame()
        inside = QVBoxLayout(self.plate)
        inside.setContentsMargins(12, 9, 12, 9)
        inside.setSpacing(2)
        self.state, self.note = label(), label("", "muted")
        inside.addWidget(self.state)
        inside.addWidget(self.note)
        column.addWidget(self.plate)

    def choose(self, n):
        self.group.setExclusive(False)
        for k, tab in enumerate(self.tabs):
            tab.setChecked(k == n)
        self.group.setExclusive(True)

    def refresh(self):
        active = system.active()
        self.network = network = tailscale.state()
        phone = (t("Access is closed") if system.blocked()
                 else t("Phones: {}", sum(m["kind"] == "phone" for m in net.alive())))
        self.state.setText(t("Service is running") if active else t("Service is stopped"))
        lines = [phone]
        if network != "ready":
            lines.append(t("Tailscale is off") if network != "missing" else t("Tailscale is not installed"))
        self.note.setText("\n".join(lines))
        name = "plate_on" if active else "plate_off"
        if self.plate.objectName() != name:
            self.plate.setObjectName(name)
            self.plate.style().unpolish(self.plate)
            self.plate.style().polish(self.plate)
        self.devices.refresh()


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("longarm")
        self.setObjectName("root")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        quick, spending, models, chats, limits = Quick(), Spending(), Models(), Chats(), Limits()
        left, right = preferences.columns()
        self.side = Sidebar(self.open, self.use)
        self.live = [self.side, quick, limits, spending, models, chats, left[0]]
        self.stack = QStackedWidget()
        self.stack.addWidget(page(t("Statistics"), quick, limits, spending, ([models], [chats])))
        self.stack.addWidget(page(t("Settings"), (left, right)))
        self.remote = RemoteView()
        self.stack.addWidget(page_of(self.remote))
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self.side)
        outer.addWidget(self.stack, 1)
        self.add_phone = AddPhone(self)
        self.join = Join(self)
        self.tailscale = TailscaleHelp(self)
        self.banner = Banner(self)
        self.open(0)
        self.setMinimumSize(900, 600)
        self.resize(1040, 720)
        self.refresh()
        self.seen = self.side.network      # at start main() shows the help itself
        timer = QTimer(self)
        timer.timeout.connect(self.refresh)
        timer.start(3000)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.add_phone.place()
        self.tailscale.place()
        self.join.place()
        self.banner.place()

    def use(self, computer):
        """Show another computer of the network."""
        self.side.choose(-1)
        self.stack.setCurrentIndex(2)
        self.remote.show_computer(computer)

    def open(self, n):
        self.stack.setCurrentIndex(n)
        self.side.choose(n)

    def refresh(self):
        if not self.isVisible() and hasattr(self, "seen"):      # in the tray: nothing to repaint
            return
        for section in self.live:
            section.refresh()
        # switched off while the app is open: ask to switch it back on, once
        if getattr(self, "seen", None) == "ready" and self.side.network != "ready":
            self.tailscale.open()
        if hasattr(self, "seen"):
            self.seen = self.side.network


def send_to_phone(paths):
    """longarm --send FILE...: offer files to the phone, used by the file manager's menu."""
    i18n.set_default(config.settings()["language"])
    added = outbox.add(paths)
    system.run("notify-send", "--", "longarm",
               t("Open the “Share” tab on the phone to take the files ({})", added) if added else t("Only files can be sent"))


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--send":
        return send_to_phone(sys.argv[2:])
    app = QApplication(sys.argv)
    app.setApplicationName("longarm")
    app.setDesktopFileName("longarm")
    app.setWindowIcon(QIcon(str(ROOT / "art/icon.svg")))
    # Space Grotesk is the typeface of the logo; Onest steps in for Cyrillic
    for name in ("space_grotesk", "onest"):
        QFontDatabase.addApplicationFont(str(ROOT / f"app/res/font/{name}.ttf"))
    font = QFont()
    font.setFamilies(["Space Grotesk", "Onest"])
    app.setFont(font)
    weights = Weights(app)
    app.installEventFilter(weights)
    app.setStyleSheet(STYLE)
    i18n.set_default(os.environ.get("LONGARM_LANGUAGE") or config.settings()["language"])
    shot = sys.argv[1] == "--screenshot" if len(sys.argv) > 2 else False     # used for the README
    if not shot:
        if tray.already_running():
            return
        system.first_run()
        net.ensure_self()
    window = Window()
    window.show()
    if not shot:
        tray.install(app, window)
    if not shot and tailscale.state() != "ready":      # nothing works without it, so say it first
        QTimer.singleShot(400, window.tailscale.open)
    if shot:
        def capture():
            if os.environ.get("LONGARM_SHOT_DRAWER"):
                window.add_phone.open()
                QTimer.singleShot(600, lambda: (window.grab().save(sys.argv[2]), app.quit()))
                return
            for n, path in enumerate(sys.argv[2:4]):
                window.open(n)
                window.resize(1040, max(window.stack.currentWidget().widget().sizeHint().height() + 4, 720))
                app.processEvents()
                window.grab().save(path)
            app.quit()
        QTimer.singleShot(800, capture)
    app.exec()


if __name__ == "__main__":
    main()
