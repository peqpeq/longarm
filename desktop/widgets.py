"""The look of the phone app on the desktop: colours and the building blocks of the pages."""
from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import (QAbstractButton, QButtonGroup, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                             QScrollArea, QVBoxLayout, QWidget)

from remote import config

BG, TEXT, MUTED, ACCENT, PICKED = "#141119", "#EDEAF5", "#8A8699", "#7C4DFF", "rgba(124,77,255,61)"
OUTLINE = "rgba(237,234,245,61)"

STYLE = f"""
QWidget {{ background: {BG}; color: {TEXT}; font-size: 14px; }}
QLabel {{ background: transparent; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#section {{ color: {ACCENT}; font-size: 13px; font-weight: 700; margin: 4px 0 6px 0; }}
QLabel#big {{ font-size: 40px; font-weight: 700; }}
QLabel#code {{ font-size: 44px; font-weight: 700; letter-spacing: 6px; }}
QFrame#rule {{ background: rgba(255,255,255,20); max-height: 1px; margin: 12px 0 8px 0; }}
QPushButton {{ border: 1.5px solid {OUTLINE}; border-radius: 19px; padding: 9px 16px; font-weight: 500; }}
QPushButton:hover {{ border-color: {ACCENT}; }}
QPushButton:checked, QPushButton#primary {{ background: {ACCENT}; border-color: {ACCENT}; }}
QPushButton#tile {{ border-radius: 18px; padding: 18px 10px; }}
QPushButton#tab {{ border: none; border-radius: 15px; padding: 8px; color: {MUTED}; }}
QPushButton#tab:checked {{ background: {PICKED}; color: {TEXT}; }}
QPushButton#close {{ border: none; padding: 4px 8px; color: {MUTED}; }}
QLineEdit, QComboBox {{ border: 1.5px solid {OUTLINE}; border-radius: 18px; padding: 8px 14px; }}
QLineEdit:focus, QComboBox:hover {{ border-color: {ACCENT}; }}
QComboBox::drop-down {{ border: none; width: 28px; }}
QComboBox QAbstractItemView {{ border: 1px solid {OUTLINE}; selection-background-color: {ACCENT}; outline: none; }}
QScrollArea {{ border: none; }}
QScrollBar:vertical {{ width: 8px; background: transparent; }}
QScrollBar::handle:vertical {{ background: rgba(237,234,245,60); border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical, QScrollBar::add-page:vertical,
QScrollBar::sub-page:vertical {{ height: 0; background: none; }}
"""


def store(key, value):
    values = config.settings()
    values[key] = value
    config.save(values)


def spaced(number):
    return f"{number:,}".replace(",", " ")


def label(text="", name=""):
    made = QLabel(text)
    made.setObjectName(name)
    made.setWordWrap(True)
    return made


def button(text, action, name=""):
    made = QPushButton(text)
    made.setObjectName(name)
    made.setCursor(Qt.CursorShape.PointingHandCursor)
    made.clicked.connect(lambda _: action())
    return made


def clear(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().deleteLater()
        elif item.layout():
            clear(item.layout())


class Section(QWidget):
    """A block with a small purple heading."""

    def __init__(self, title, rule=True):
        super().__init__()
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(0, 0, 0, 0)
        if rule:
            line = QFrame()
            line.setObjectName("rule")
            line.setFixedHeight(21)
            line.setStyleSheet("background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0.55 transparent, "
                               "stop:0.56 rgba(255,255,255,22), stop:0.62 transparent); margin: 0;")
            self.column.addWidget(line)
        self.title = self.label(title, "section")

    def add(self, widget):
        self.column.addWidget(widget)
        return widget

    def label(self, text, name=""):
        return self.add(label(text, name))

    def row(self, *widgets):
        row = QHBoxLayout()
        for widget in widgets:
            row.addWidget(widget)
        self.column.addLayout(row)

    def buttons(self, *buttons):
        made = [button(text, action) for text, action in buttons]
        self.row(*made)
        return made

    def field(self, caption, value, changed, hint=""):
        self.label(caption, "muted")
        field = QLineEdit(value)
        field.setPlaceholderText(hint)
        field.editingFinished.connect(lambda: changed(field.text().strip()))
        return self.add(field)


class Segmented(QWidget):
    """A row of pills where one is chosen."""

    def __init__(self, choices, current, changed):
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        group = QButtonGroup(self)
        for value, text in choices:
            pill = QPushButton(text)
            pill.setCheckable(True)
            pill.setChecked(value == current)
            pill.setCursor(Qt.CursorShape.PointingHandCursor)
            pill.clicked.connect(lambda _, value=value: changed(value))
            group.addButton(pill)
            row.addWidget(pill)


class Switch(QAbstractButton):
    """A line of text with an on/off switch on the right."""

    def __init__(self, text, on, changed):
        super().__init__()
        self.setText(text)
        self.setCheckable(True)
        self.setChecked(on)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(34)
        self.toggled.connect(changed)

    def paintEvent(self, _):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QColor(TEXT))
        painter.drawText(self.rect().adjusted(0, 0, -52, 0), Qt.AlignmentFlag.AlignVCenter, self.text())
        track = QRectF(self.width() - 42, self.height() / 2 - 11, 40, 22)
        on = self.isChecked()
        painter.setPen(QPen(QColor(ACCENT) if on else QColor(237, 234, 245, 70), 1.5))
        painter.setBrush(QColor(ACCENT) if on else QColor(0, 0, 0, 0))
        painter.drawRoundedRect(track, 11, 11)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(TEXT) if on else QColor(MUTED))
        painter.drawEllipse(QRectF(track.x() + (21 if on else 3), track.y() + 3, 16, 16))


class Chart(QWidget):
    """Bars: tokens spent in each of the last days."""

    def __init__(self):
        super().__init__()
        self.days = []
        self.setMinimumHeight(130)
        self.setMouseTracking(True)

    def show_days(self, days):
        if days != self.days:
            self.days = days
            self.update()

    def mouseMoveEvent(self, event):
        if self.days:
            day = self.days[min(int(event.position().x() * len(self.days) / max(self.width(), 1)), len(self.days) - 1)]
            self.setToolTip(f"{day['date'][8:]}.{day['date'][5:7]}: {spaced(day['tokens'])} токенов")

    def paintEvent(self, _):
        if not self.days:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        small = QFont(self.font())
        small.setPixelSize(10)
        painter.setFont(small)
        step, height = self.width() / len(self.days), self.height() - 18
        top = max(day["tokens"] for day in self.days) or 1
        for n, day in enumerate(self.days):
            tall = max(height * day["tokens"] / top, 4)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(ACCENT) if day["tokens"] else QColor(237, 234, 245, 30))
            painter.drawRoundedRect(QRectF(n * step + 3, height - tall, step - 6, tall), 3, 3)
            painter.setPen(QColor(MUTED))
            painter.drawText(QRectF(n * step, height + 3, step, 15), Qt.AlignmentFlag.AlignCenter, day["date"][8:])


def page(*sections):
    """A scrollable page made of sections."""
    body = QWidget()
    column = QVBoxLayout(body)
    column.setContentsMargins(24, 6, 24, 18)
    for section in sections:
        column.addWidget(section)
    column.addStretch()
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setWidget(body)
    return area
