"""A wide notice that drops from the top of the window: which phone is ringing, and the button that stops it."""
from PyQt6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, QSize, QTimer
from PyQt6.QtWidgets import QFrame, QHBoxLayout

from longarm.system import ring
from longarm.core.i18n import t
from longarm.desktop.ui.widgets import button, icon, label

LASTS = 60_000      # the phone stops by itself after a minute
MARGIN, TOP = 24, 14


class Banner(QFrame):
    def __init__(self, window):
        super().__init__(window)
        self.setObjectName("banner")
        self.phone = None
        line = QHBoxLayout(self)
        line.setContentsMargins(18, 12, 12, 12)
        line.setSpacing(14)
        bell = label()
        bell.setPixmap(icon("bell").pixmap(QSize(22, 22)))
        bell.setFixedWidth(22)
        line.addWidget(bell)
        self.text = label()
        line.addWidget(self.text, 1)
        self.stop = button(t("Stop ringing"), self.silence, "primary")
        line.addWidget(self.stop)
        line.addWidget(button("✕", self.leave, "close"))
        self.slide = QPropertyAnimation(self, b"pos", self)
        self.slide.setDuration(220)
        self.slide.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.slide.finished.connect(self.arrived)
        self.leaving = False
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.leave)
        self.hide()

    def ring(self, member):
        self.phone = member["id"]
        ring.call(self.phone)
        heard = ring.listening(self.phone)
        self.text.setText(t("“{}” is ringing", member["name"]) if heard else
                          t("“{}” is not listening. On the phone open the settings of longarm and switch on "
                            "“Ring when the computer asks”; Tailscale has to be on.", member["name"]))
        self.stop.setVisible(heard)
        self.timer.start(LASTS)
        self.leaving = False
        self.show()
        self.raise_()
        self.place()
        self.move_to(QPoint(MARGIN, -self.height()), QPoint(MARGIN, TOP))

    def place(self):
        """Across the content, beside the sidebar."""
        if self.isHidden():
            return
        left = self.parentWidget().side.width() + MARGIN
        width = self.parentWidget().width() - left - MARGIN
        self.setFixedSize(width, max(self.layout().heightForWidth(width), self.layout().sizeHint().height()))
        self.move(left, TOP)

    def move_to(self, start, end):
        left = self.parentWidget().side.width() + MARGIN
        self.slide.stop()
        self.slide.setStartValue(QPoint(left, start.y()))
        self.slide.setEndValue(QPoint(left, end.y()))
        self.slide.start()

    def silence(self):
        ring.stop(self.phone)
        self.leave()

    def leave(self):
        self.timer.stop()
        self.leaving = True
        self.move_to(self.pos(), QPoint(MARGIN, -self.height()))

    def arrived(self):
        if self.leaving:
            self.hide()
