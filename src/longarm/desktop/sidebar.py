"""The left side: the logo, the two views, the devices and the state of the service."""
import re

from PyQt6.QtCore import QByteArray, QSize, Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtSvgWidgets import QSvgWidget
from PyQt6.QtWidgets import QButtonGroup, QFrame, QPushButton, QVBoxLayout, QWidget

from longarm.core.i18n import t
from longarm.desktop import host
from longarm.desktop.devices_view import Devices
from longarm.desktop.drawers import tailscale
from longarm.desktop.ui.widgets import icon, label
from longarm.paths import ART, WORDMARK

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
        mark.load(QByteArray(re.sub("<rect id=\"background\"[^>]*/>", "", (ART / "logo.svg").read_text()).encode()))
        mark.setStyleSheet("background: transparent;")
        mark.setFixedSize(150, 103)
        column.addWidget(mark, alignment=Qt.AlignmentFlag.AlignHCenter)
        word = label()
        word.setPixmap(QPixmap(str(WORDMARK)).scaledToWidth(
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
        active = host.active()
        self.network = network = tailscale.state()
        online = active and network == "ready"
        dot = "#46C878" if online else "#FF5A67"
        self.state.setText(f'<span style="color:{dot}">●</span>&nbsp;&nbsp;' + (t("Online") if online else t("Offline")))
        lines = [t("Access is closed")] if host.blocked() else []
        if not active:
            lines.append(t("Service is stopped"))
        if network != "ready":
            lines.append(t("Tailscale is off") if network != "missing" else t("Tailscale is not installed"))
        self.note.setText("\n".join(lines))
        self.note.setVisible(bool(lines))
        name = "plate_on" if online else "plate_off"
        if self.plate.objectName() != name:
            self.plate.setObjectName(name)
            self.plate.style().unpolish(self.plate)
            self.plate.style().polish(self.plate)
        self.devices.refresh()
