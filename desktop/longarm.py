#!/usr/bin/env python3
"""longarm desktop app: service status, phone pairing and the settings of this computer."""
import os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "server"))

from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QFont, QFontDatabase, QIcon
from PyQt6.QtWidgets import QApplication, QCheckBox, QFileDialog, QLabel, QMessageBox, QScrollArea, QVBoxLayout, QWidget

from remote import config
from assistant import Assistant
from computers import Computers
from widgets import STYLE, Section, run, store

SERVICE = "phone-remote"
FEATURE_NAMES = {
    "screen": "Показывать экран телефону",
    "input": "Управлять мышью и клавиатурой",
    "clipboard": "Общий буфер обмена",
    "files": "Принимать файлы",
    "power": "Сон, перезагрузка, выключение",
    "chat": "Чат с помощником",
}


class Service(Section):
    def __init__(self):
        super().__init__("Служба")
        self.text = self.label("")
        self.toggle, _ = self.buttons(("", self.toggle_service), ("Перезапустить", lambda: self.systemctl("restart")))
        self.block, = self.buttons(("", self.toggle_block))

    def systemctl(self, verb):
        run("systemctl", "--user", verb, SERVICE)
        self.refresh()

    def toggle_service(self):
        self.systemctl("stop" if run("systemctl", "--user", "is-active", SERVICE) == "active" else "start")

    def toggle_block(self):
        blocked = Path(config.BLOCK)
        if blocked.exists():
            blocked.unlink()
        else:
            blocked.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            blocked.touch()
        self.refresh()

    def refresh(self):
        active = run("systemctl", "--user", "is-active", SERVICE) == "active"
        blocked = os.path.exists(config.BLOCK)
        self.text.setText(("● Работает" if active else "○ Остановлена") + (" · телефон отключён" if blocked else ""))
        self.toggle.setText("Остановить" if active else "Запустить")
        self.block.setText("Подключить телефон" if blocked else "Отключить телефон")
        self.block.setObjectName("primary" if blocked else "")
        self.block.style().polish(self.block)


class Phone(Section):
    def __init__(self):
        super().__init__("Телефон")
        self.text = self.label("")
        self.unpair, = self.buttons(("Отвязать ключ", self.unpair_phone))

    def unpair_phone(self):
        question = "Отвязать ключ телефона? Следующий телефон, приславший ключ, будет привязан вместо него."
        if QMessageBox.question(self, "longarm", question) == QMessageBox.StandardButton.Yes:
            Path(config.PHONE_KEY).unlink(missing_ok=True)
            self.refresh()

    def refresh(self):
        paired = os.path.exists(config.PHONE_KEY)
        self.text.setText("Ключ телефона привязан: управление и разблокировка по отпечатку."
                          if paired else "Телефон ещё не привязан: это случится при первом отпечатке.")
        self.unpair.setEnabled(paired)


class Permissions(Section):
    def __init__(self):
        super().__init__("Что разрешено телефону")
        values = config.settings()
        for feature, text in FEATURE_NAMES.items():
            box = QCheckBox(text)
            box.setChecked(values["allow"][feature])
            box.toggled.connect(lambda on, feature=feature: self.allow(feature, on))
            self.column.addWidget(box)
        self.downloads = self.field("Куда складывать файлы с телефона", values["downloads"], lambda v: store("downloads", v))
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


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("longarm")
        self.setWindowIcon(QIcon(str(ROOT / "art/logo.svg")))
        page = QWidget()
        column = QVBoxLayout(page)
        column.setContentsMargins(24, 20, 24, 20)
        word = QLabel('long<span style="color:#7C4DFF">arm</span>')
        word.setStyleSheet("font-size: 34px; font-weight: 700;")
        column.addWidget(word)
        slogan = QLabel("Your PC. Within reach.")
        slogan.setObjectName("muted")
        column.addWidget(slogan)
        self.live = [Service(), Phone(), Assistant()]
        for section in self.live + [Computers(), Permissions()]:
            column.addWidget(section)
        column.addStretch()
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setWidget(page)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(area)
        self.resize(520, 860)
        self.refresh()
        timer = QTimer(self)
        timer.timeout.connect(self.refresh)
        timer.start(3000)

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
    window = Window()
    window.show()
    if len(sys.argv) == 3 and sys.argv[1] == "--screenshot":     # used for the README
        window.resize(520, window.findChild(QScrollArea).widget().sizeHint().height())
        QTimer.singleShot(800, lambda: (window.grab().save(sys.argv[2]), app.quit()))
    app.exec()


if __name__ == "__main__":
    main()
