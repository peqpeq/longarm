"""Joining the network of another computer: its address and the code it shows."""
from PyQt6.QtWidgets import QLineEdit

from longarm.desktop import host
from longarm.desktop.ui.drawer import Drawer
from longarm.core import config
from longarm.network import net
from longarm.core.i18n import t
from longarm.desktop.ui.widgets import button, label
from longarm.desktop.ui.work import in_background


class Join(Drawer):
    title = "Join a network"

    def fill(self):
        self.column.addWidget(label(t("On the other computer press “Add a device”, then type here what it shows."), "muted"))
        self.fields = []
        for caption, example in ((t("Address"), "100.x.y.z"), (t("Code"), "000000")):
            self.column.addWidget(label(caption, "muted"))
            field = QLineEdit()
            field.setPlaceholderText(example)
            self.column.addWidget(field)
            self.fields.append(field)
        self.go = button(t("Join"), self.join, "primary")
        self.column.addWidget(self.go)
        self.state = label("", "muted")
        self.column.addWidget(self.state)
        self.column.addStretch()

    def join(self):
        address, code = (field.text().strip() for field in self.fields)
        if not address.startswith("100.") or len(code) != 6:
            return self.state.setText(t("The computer's Tailscale address is needed (starts with 100.)"))
        self.state.setText(t("Connecting…"))
        self.go.setEnabled(False)

        def work():
            ident = net.join(address, code)
            values = config.settings()
            values["id"] = ident
            config.save(values)
            host.service("restart")
            net.sync()

        def done(_, error):
            self.go.setEnabled(True)
            self.state.setText(t("It did not work: {}", error) if error else t("Done: this computer is in the network."))

        in_background(self, work, done)
