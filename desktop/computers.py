"""This computer and the other ones the phone controls."""
import json, urllib.request
from pathlib import Path

from PyQt6.QtWidgets import QMessageBox, QVBoxLayout

from remote import config
from widgets import Section, clear


def ask(address, secret):
    """Status of another computer: it tells its id and the network card that wakes it."""
    request = urllib.request.Request(f"http://{address}:{config.PORT}/status", headers={"Authorization": f"Bearer {secret}"})
    return json.load(urllib.request.urlopen(request, timeout=5))


class Card(Section):
    """One computer in the list."""

    def __init__(self, owner, index, computer):
        super().__init__(computer.get("name") or "Новый компьютер", rule=False)
        self.index = index
        self.field("Название", computer.get("name", ""), lambda v: self.set("name", v))
        self.field("Адрес в Tailscale", computer.get("address", ""), lambda v: self.set("address", v), "100.x.y.z")
        self.ident = self.field("Идентификатор (как у него самого)", computer.get("id", ""),
                                lambda v: self.set("id", v), "заполнится сам")
        self.mac = self.field("MAC, чтобы будить его", computer.get("mac", ""), lambda v: self.set("mac", v),
                              "заполнится сам")
        self.field("Его токен, если отличается от здешнего", computer.get("token", ""), lambda v: self.set("token", v))
        self.buttons(("Спросить у компьютера", self.detect), ("Убрать", lambda: owner.remove(index)))

    def set(self, key, value):
        values = config.settings()
        values["computers"][self.index][key] = value
        config.save(values)

    def detect(self):
        computer = config.settings()["computers"][self.index]
        try:
            status = ask(computer.get("address", ""), computer.get("token") or Path(config.TOKEN_FILE).read_text().strip())
        except (OSError, ValueError) as e:
            return QMessageBox.warning(self, "longarm", f"Не отвечает: {e}")
        for key, field, value in (("id", self.ident, status.get("id")), ("mac", self.mac, (status.get("wake") or {}).get("mac"))):
            if value:
                field.setText(value)
                self.set(key, value)


class Computers(Section):
    def __init__(self):
        super().__init__("Компьютеры")
        values = config.settings()
        self.field("Название этого компьютера", values["name"], lambda v: self.rename("name", v))
        self.field("Его идентификатор (после смены подключите телефон заново)", values["id"],
                   lambda v: self.rename("id", v))
        self.cards = QVBoxLayout()
        self.column.addLayout(self.cards)
        self.buttons(("Добавить компьютер", self.add_computer))
        self.label("После изменений нажмите «Добавить телефон», чтобы он получил новый список.", "muted")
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
