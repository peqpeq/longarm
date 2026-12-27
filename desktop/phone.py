"""Adding a phone: shows the address and a one time code, and a QR code when qrencode is there."""
import shutil, subprocess

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QDialog, QMessageBox, QVBoxLayout

import system
from remote import pairing
from widgets import button, label


class AddPhone(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("longarm: добавить телефон")
        self.setFixedWidth(380)
        column = QVBoxLayout(self)
        column.setContentsMargins(24, 20, 24, 20)
        column.setSpacing(10)
        address = pairing.address()
        if not address or not system.active():
            column.addWidget(label("Сначала включите Tailscale и службу longarm."))
            return
        code = pairing.start()
        for text, name in ((("1. Поставьте longarm на телефон и включите Tailscale.\n"
                             "2. Введите в приложении:"), ""), ("Адрес", "muted"), (address, "section"),
                           ("Код", "muted"), (code, "code")):
            column.addWidget(label(text, name))
        picture = self.qr(f"longarm://pair?a={address}&c={code}")
        if picture:
            column.addWidget(label("Или нажмите на телефоне «Сканировать QR-код»:", "muted"))
            column.addWidget(picture, alignment=Qt.AlignmentFlag.AlignCenter)
        if system.apk():
            column.addWidget(button("Установить приложение по USB", self.install))
        self.state = label("Жду телефон… Код действует 5 минут.", "muted")
        column.addWidget(self.state)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check)
        self.timer.start(1000)
        self.finished.connect(lambda _: pairing.stop())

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
