"""The other computers the phone controls, and the settings file that is built into the phone app."""
import json, os, re, urllib.request
from pathlib import Path

from PyQt6.QtWidgets import QMessageBox, QVBoxLayout, QWidget

from remote import config
from widgets import Section, run

PHONE_FILE = Path(__file__).resolve().parent.parent / "app/assets/computers.json"


def token():
    return Path(config.TOKEN_FILE).read_text().strip()


def ask(address, secret):
    """Status of another computer: it tells its id and the network card that wakes it."""
    request = urllib.request.Request(f"http://{address}:{config.PORT}/status", headers={"Authorization": f"Bearer {secret}"})
    return json.load(urllib.request.urlopen(request, timeout=5))


class Card(Section):
    """One computer in the list."""

    def __init__(self, owner, index, computer):
        super().__init__(computer.get("name") or "Новый компьютер")
        self.owner, self.index = owner, index
        self.name = self.field("Название в приложении", computer.get("name", ""), lambda v: self.set("name", v))
        self.field("Адрес в Tailscale", computer.get("address", ""), lambda v: self.set("address", v), "100.x.y.z")
        self.ident = self.field("Идентификатор (как в настройках того компьютера)", computer.get("id", ""),
                                lambda v: self.set("id", v), "заполнится сам")
        self.mac = self.field("MAC (чтобы будить его)", computer.get("mac", ""), lambda v: self.set("mac", v),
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
            status = ask(computer.get("address", ""), computer.get("token") or token())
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
        self.field("Его идентификатор (латиницей; после смены соберите приложение заново)", values["id"],
                   lambda v: self.rename("id", v))
        holder = QWidget()
        self.cards = QVBoxLayout(holder)
        self.cards.setContentsMargins(0, 0, 0, 0)
        self.column.addWidget(holder)
        self.buttons(("Добавить компьютер", self.add))
        self.buttons(("Записать настройки для телефона", self.write_phone_file))
        self.show_cards()

    def rename(self, key, value):
        if value:
            values = config.settings()
            values[key] = value
            config.save(values)

    def show_cards(self):
        while self.cards.count():
            self.cards.takeAt(0).widget().deleteLater()
        for index, computer in enumerate(config.settings()["computers"]):
            self.cards.addWidget(Card(self, index, computer))

    def add(self):
        values = config.settings()
        values["computers"] = values["computers"] + [{"id": "", "name": "", "address": "", "mac": "", "token": ""}]
        config.save(values)
        self.show_cards()

    def remove(self, index):
        values = config.settings()
        del values["computers"][index]
        config.save(values)
        self.show_cards()

    def write_phone_file(self):
        """app/assets/computers.json: this computer first, then the others. It is built into the APK."""
        try:
            own_token = token()
        except OSError:
            return QMessageBox.warning(self, "longarm", "Ключа службы ещё нет: сначала запустите службу.")
        address = run("tailscale", "ip", "-4").split("\n")[0]
        if not address:
            return QMessageBox.warning(self, "longarm", "Tailscale не запущен.")
        values = config.settings()
        listed = [{"id": values["id"], "name": values["name"], "url": f"http://{address}:{config.PORT}", "token": own_token}]
        skipped = 0
        for c in values["computers"]:
            if c.get("id") == values["id"] or not (c.get("id") and c.get("address") and re.fullmatch(r"[\w.\-]+", c["address"])):
                skipped += 1
                continue
            listed.append({"id": c["id"], "name": c.get("name") or c["id"], "url": f"http://{c['address']}:{config.PORT}",
                           "token": c.get("token") or own_token})
        PHONE_FILE.parent.mkdir(parents=True, exist_ok=True)
        with os.fdopen(os.open(PHONE_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
            json.dump(listed, f, ensure_ascii=False, indent=2)
        note = f"\nПропущено без адреса или идентификатора: {skipped}." if skipped else ""
        QMessageBox.information(self, "longarm", f"Записано компьютеров: {len(listed)}.{note}\nТеперь соберите приложение: sh app/build.sh")
