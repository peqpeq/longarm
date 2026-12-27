"""Adding a device: the panel with the address, a one time code and its QR code."""
import shutil, subprocess

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QMessageBox

from longarm.desktop import host
from longarm.desktop.drawers import tailscale
from longarm.desktop.ui.drawer import Drawer
from longarm.network import pairing
from longarm.desktop.ui.widgets import button, label
from longarm.core.i18n import t


class AddPhone(Drawer):
    title = "Add a device"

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
        if not host.active():
            self.column.addWidget(label(t("Start the longarm service first.")))
            self.column.addStretch()
            return
        code = pairing.start()
        for text, name in ((t("Phone: install longarm, switch Tailscale on and press “Scan the QR code”. Computer: open longarm and press “Join a network”."), "muted"),
                           (t("Or type it in. Address:"), "muted"), (address, "section"), (t("Code"), "muted"),
                           (code, "code")):
            self.column.addWidget(label(text, name))
        picture = self.qr(f"longarm://pair?a={address}&c={code}")
        if picture:
            self.column.addWidget(picture, alignment=Qt.AlignmentFlag.AlignCenter)
        self.state = label(t("Waiting for the device… The code works for 5 minutes."), "muted")
        self.column.addWidget(self.state)
        self.column.addStretch()
        if host.apk():
            self.column.addWidget(button(t("Install the app over USB"), self.install))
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
            self.state.setText(t("Done: the device is connected (or the code expired)."))

    def install(self):
        ok, output = host.install_apk()
        message = t("Installed.") if ok else t("It did not work:\n{}\n\nSwitch on USB debugging on the phone.", output[-300:])
        QMessageBox.information(self, "longarm", message)
