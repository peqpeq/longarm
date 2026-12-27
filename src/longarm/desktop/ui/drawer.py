"""A panel that slides out from the right over the window."""
from PyQt6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, Qt
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from longarm.desktop.ui.widgets import button, clear, label
from longarm.core.i18n import t

WIDTH = 390


class Drawer(QWidget):
    """Shades the window and moves the panel in over it. A click on the shade or Escape closes it."""

    title = ""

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
        self.closing = False
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.hide()

    def fill(self):
        """Put the content into self.column; runs on every opening."""

    def closed(self):
        """Stop whatever the panel was doing."""

    def open(self):
        clear(self.column)
        head = QHBoxLayout()
        head.addWidget(label(t(self.title), "title"), 1)
        head.addWidget(button("✕", self.close_panel, "close"))
        self.column.addLayout(head)
        self.fill()
        self.closing = False
        self.place()
        self.show()
        self.raise_()
        self.setFocus()
        self.move_panel(self.width(), self.width() - WIDTH)

    def close_panel(self):
        self.closing = True
        self.closed()
        self.move_panel(self.panel.x(), self.width())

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

    def paintEvent(self, _):
        QPainter(self).fillRect(self.rect(), QColor(0, 0, 0, 120))

    def mousePressEvent(self, event):
        if not self.panel.geometry().contains(event.position().toPoint()):
            self.close_panel()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close_panel()
