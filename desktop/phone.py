"""Adding a phone: a panel that slides out from the right with the address, a one time code and its QR code."""
import shutil, subprocess

from PyQt6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, Qt, QTimer
from PyQt6.QtGui import QColor, QPainter, QPixmap
from PyQt6.QtWidgets import QHBoxLayout, QMessageBox, QVBoxLayout, QWidget

import system
from remote import pairing
from widgets import button, clear, label

WIDTH = 390


class AddPhone(QWidget):
    """Covers the window with a shade; the panel moves in over it. A click on the shade closes it."""

    def __init__(self, window):
        super().__init__(window)
        self.panel = QWidget(self)
        self.panel.setObjectName("drawer")
        self.panel.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.column = QVBoxLayout(self.panel)
        self.column.setContentsMargins(26, 20, 26, 20)
        self.column.setSpacing(8)
        self.slide = QPropertyAnimation(self.panel, b"pos", self)
        self.slide.setDuration(220)
        self.slide.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.slide.finished.connect(lambda: self.closing and self.hide())
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check)
        self.closing = False
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.hide()

    def place(self):
        self.resize(self.parentWidget().size())
        self.panel.resize(WIDTH, self.height())
        if not self.closing:
            self.slide.stop()
            self.panel.move(self.width() - WIDTH, 0)

    def move_panel(self, start, end):
        self.slide.stop()
        self.slide.setStartValue(QPoint(start, 0))
        self.slide.setEndValue(QPoint(end, 0))
        self.slide.start()

    def open(self):
        self.fill()
        self.closing = False
        self.place()
        self.show()
        self.raise_()
        self.setFocus()
        self.move_panel(self.width(), self.width() - WIDTH)

    def close_panel(self):
        self.closing = True
        self.timer.stop()
        pairing.stop()
        self.move_panel(self.panel.x(), self.width())

    def paintEvent(self, _):
        QPainter(self).fillRect(self.rect(), QColor(0, 0, 0, 120))

    def mousePressEvent(self, event):
        if not self.panel.geometry().contains(event.position().toPoint()):
            self.close_panel()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close_panel()

    def fill(self):
        clear(self.column)
        head = QHBoxLayout()
        head.addWidget(label("Добавить телефон", "title"), 1)
        head.addWidget(button("✕", self.close_panel, "close"))
        self.column.addLayout(head)
        address = pairing.address()
        if not address or not system.active():
            self.column.addWidget(label("Сначала включите Tailscale и службу longarm."))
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
