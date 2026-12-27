"""This computer in the network: its name and the ways in."""
from longarm.core import config
from longarm.network import net
from longarm.core.i18n import t
from longarm.desktop.ui.widgets import Section


class Computers(Section):
    def __init__(self):
        super().__init__(t("Network"))
        self.field(t("Name of this computer"), config.settings()["name"], self.rename)
        self.buttons((t("Add a device"), lambda: self.window().add_phone.open()),
                     (t("Join a network"), lambda: self.window().join.open()))
        self.label(t("Phones and computers connect with a one time code. Each gets a key of its own; "
                     "remove a device in the list on the left to shut it out."), "muted")

    def rename(self, value):
        if value:
            values = config.settings()
            values["name"] = value
            config.save(values)
            net.ensure_self()
            net.sync_soon()
