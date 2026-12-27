"""Second view: the settings."""
import os
from pathlib import Path

from PyQt6.QtWidgets import QFileDialog, QMessageBox

import system
from assistant import Assistant
from computers import Computers
from remote import config
from widgets import Section, Switch, store

FEATURES = {
    "screen": "Показывать экран",
    "input": "Управлять мышью и клавиатурой",
    "clipboard": "Общий буфер обмена",
    "files": "Принимать файлы",
    "power": "Сон, перезагрузка, выключение",
    "chat": "Чат с помощником",
    "notifications": "Уведомления и звонки с телефона",
}


class Permissions(Section):
    def __init__(self):
        super().__init__("Что разрешено телефону")
        values = config.settings()
        for feature, text in FEATURES.items():
            self.add(Switch(text, values["allow"][feature], lambda on, feature=feature: self.allow(feature, on)))
        self.add(Switch("Показывать текст уведомлений", values["notify_text"],
                        lambda on: store("notify_text", on)))
        self.downloads = self.field("Куда складывать файлы с телефона", values["downloads"],
                                    lambda v: store("downloads", v))
        self.buttons(("Выбрать папку", self.choose_folder))

    def allow(self, feature, on):
        values = config.settings()
        values["allow"][feature] = on
        config.save(values)

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Папка для файлов с телефона")
        if folder:
            self.downloads.setText(folder)
            store("downloads", folder)


class Access(Section):
    def __init__(self):
        super().__init__("Доступ")
        self.unpair, = self.buttons(("Отвязать ключ отпечатка", self.unpair_phone))
        if system.firewall_present():
            self.label("Если телефон не достаёт до компьютера, откройте порт (спросит пароль).", "muted")
            self.buttons(("Открыть порт для Tailscale", self.open_port))
        self.refresh()

    def unpair_phone(self):
        question = "Отвязать ключ телефона? Следующий телефон, приславший ключ, будет привязан вместо него."
        if QMessageBox.question(self, "longarm", question) == QMessageBox.StandardButton.Yes:
            Path(config.PHONE_KEY).unlink(missing_ok=True)
            self.refresh()

    def open_port(self):
        ok, output = system.open_port()
        QMessageBox.information(self, "longarm", "Порт открыт." if ok else f"Не получилось:\n{output[-300:]}")

    def refresh(self):
        self.unpair.setEnabled(os.path.exists(config.PHONE_KEY))


def columns():
    """The two columns of the settings view."""
    return [Assistant(), Permissions()], [Computers(), Access()]
