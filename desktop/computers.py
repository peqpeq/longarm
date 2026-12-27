"""This computer and the other ones the phone controls."""
import json, urllib.request
from pathlib import Path

from PyQt6.QtWidgets import QMessageBox, QVBoxLayout

from remote import config
from widgets import Section, clear
from remote.i18n import t


def ask(address, secret):
    """Status of another computer: it tells its id and the network card that wakes it."""
    request = urllib.request.Request(f"http://{address}:{config.PORT}/status", headers={"Authorization": f"Bearer {secret}"})
    return json.load(urllib.request.urlopen(request, timeout=5))


class Card(Section):
    """One computer in the list."""

    def __init__(self, owner, index, computer):
        super().__init__(computer.get("name") or t("New computer"))
        self.index = index
        self.field(t("Name"), computer.get("name", ""), lambda v: self.set("name", v))
        self.field(t("Tailscale address"), computer.get("address", ""), lambda v: self.set("address", v), "100.x.y.z")
        self.ident = self.field(t("Identifier (the one it uses itself)"), computer.get("id", ""),
                                lambda v: self.set("id", v), t("filled in automatically"))
        self.mac = self.field(t("MAC, to wake it"), computer.get("mac", ""), lambda v: self.set("mac", v),
                              t("filled in automatically"))
        self.field(t("Its token, if not the same as here"), computer.get("token", ""), lambda v: self.set("token", v))
        self.buttons((t("Ask the computer"), self.detect), (t("Remove"), lambda: owner.remove(index)))

    def set(self, key, value):
        values = config.settings()
        values["computers"][self.index][key] = value
        config.save(values)

    def detect(self):
        computer = config.settings()["computers"][self.index]
        try:
            status = ask(computer.get("address", ""), computer.get("token") or Path(config.TOKEN_FILE).read_text().strip())
        except (OSError, ValueError) as e:
            return QMessageBox.warning(self, "longarm", t("No answer: {}", e))
        for key, field, value in (("id", self.ident, status.get("id")), ("mac", self.mac, (status.get("wake") or {}).get("mac"))):
            if value:
                field.setText(value)
                self.set(key, value)


class Computers(Section):
    def __init__(self):
        super().__init__(t("Computers"))
        values = config.settings()
        self.field(t("Name of this computer"), values["name"], lambda v: self.rename("name", v))
        self.field(t("Its identifier (pair the phone again after changing it)"), values["id"],
                   lambda v: self.rename("id", v))
        self.cards = QVBoxLayout()
        self.column.addLayout(self.cards)
        self.buttons((t("Add a computer"), self.add_computer))
        self.label(t("After changes press “Add a phone” so the phone gets the new list."), "muted")
        self.show_cards()

    def rename(self, key, value):
        if value:
            values = config.settings()
            values[key] = value
            config.save(values)

    def show_cards(self):
        clear(self.cards)
        for index, computer in enumerate(config.settings()["computers"]):
            self.cards.addWidget(Card(self, index, computer))

    def add_computer(self):
        values = config.settings()
        values["computers"] = values["computers"] + [{"id": "", "name": "", "address": "", "mac": "", "token": ""}]
        config.save(values)
        self.show_cards()

    def remove(self, index):
        values = config.settings()
        del values["computers"][index]
        config.save(values)
        self.show_cards()
