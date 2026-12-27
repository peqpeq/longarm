"""Adding a phone: the panel with the address, a one time code and its QR code."""
import shutil, subprocess

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QMessageBox

import system, tailscale
from drawer import Drawer
from remote import pairing
from widgets import button, label


class AddPhone(Drawer):
    title = "Добавить телефон"

    def __init__(self, window):
        super().__init__(window)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check)

    def open(self):
        if tailscale.state() != "ready":
            return self.window().tailscale.open()
        super().open()

    def closed(self):
        self.timer.stop()
        pairing.stop()

    def fill(self):
        address = pairing.address()
        if not system.active():
            self.column.addWidget(label("Сначала запустите службу longarm."))
            self.column.addStretch()
            return
        code = pairing.start()
        for text, name in (("Поставьте longarm на телефон, включите Tailscale и нажмите «Сканировать QR-код».", "muted"),
                           ("Или введите вручную. Адрес:", "muted"), (address, "section"), ("Код", "muted"),
                           (code, "code")):
            self.column.addWidget(label(text, name))
        picture = self.qr(f"longarm://pair?a={address}&c={code}")
        if picture:
            self.column.addWidget(picture, alignment=Qt.AlignmentFlag.AlignCenter)
        self.state = label("Жду телефон… Код действует 5 минут.", "muted")
        self.column.addWidget(self.state)
        self.column.addStretch()
        if system.apk():
            self.column.addWidget(button("Установить приложение по USB", self.install))
        self.timer.start(1000)

    def qr(self, text):
        if not shutil.which("qrencode"):
            return None
        png = subprocess.run(["qrencode", "-o", "-", "-t", "PNG", "-s", "5", "-m", "2", text], capture_output=True).stdout
        picture = QPixmap()
        if not picture.loadFromData(png):
            return None
        shown = label()
        shown.setPixmap(picture)
        return shown

    def check(self):
        if not pairing.waiting():
            self.timer.stop()
            self.state.setText("Готово: телефон подключён (или код истёк).")

    def install(self):
        ok, output = system.install_apk()
        message = "Установлено." if ok else f"Не получилось:\n{output[-300:]}\n\nВключите на телефоне отладку по USB."
        QMessageBox.information(self, "longarm", message)
