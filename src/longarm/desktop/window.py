"""The window: the sidebar, the views and the panels that slide over them."""
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QHBoxLayout, QStackedWidget, QWidget

from longarm.core.i18n import t
from longarm.desktop.drawers.join import Join
from longarm.desktop.drawers.phone import AddPhone
from longarm.desktop.drawers.tailscale import TailscaleHelp
from longarm.desktop.pages import preferences
from longarm.desktop.pages.overview import Chats, Models, Quick, Spending
from longarm.desktop.pages.remote_view import RemoteView
from longarm.desktop.settings.limits_view import Limits
from longarm.desktop.sidebar import Sidebar
from longarm.desktop.ui.banner import Banner
from longarm.desktop.ui.widgets import page, page_of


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
