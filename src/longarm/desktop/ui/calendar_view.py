"""Tokens per day of one month: a calendar whose squares get brighter the more was spent."""
import datetime

from PyQt6.QtCore import QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import QWidget

from longarm.desktop.ui.widgets import ACCENT, MUTED, TEXT
from longarm.core.i18n import t

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
WEEKDAYS = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
CELL, GAP, TOP = 24, 4, 20
SHADES = (80, 135, 195, 255)      # how solid the purple is, from a quiet day to the busiest one


class Calendar(QWidget):
    """A row is a week. The wheel (or scroll()) turns the months."""

    pointed = pyqtSignal(object)      # the date under the mouse, or None
    moved = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.days, self.back, self.hover = {}, 0, None
        self.fit()
        self.setMouseTracking(True)

    def fit(self):
        """As tall as the weeks of the shown month."""
        weeks = (self.month().weekday() + sum(1 for _ in self.dates()) + 6) // 7
        self.setFixedHeight(TOP + weeks * (CELL + GAP))

    def show_days(self, days):
        if days != self.days:
            self.days = days
            self.update()

    def month(self):
        """The first day of the month on screen."""
        today = datetime.date.today()
        year, month = divmod(today.year * 12 + today.month - 1 - self.back, 12)
        return datetime.date(year, month + 1, 1)

    def period(self):
        shown = self.month()
        return f"{t(MONTHS[shown.month - 1])} {shown.year}"

    def key(self):
        """How the dates of the shown month begin in the statistics."""
        return self.month().strftime("%Y-%m")

    def scroll(self, months):
        """Positive goes into the past: at least a year back, further while there is data."""
        today = datetime.date.today()
        oldest = min((datetime.date.fromisoformat(d) for d in self.days), default=today)
        limit = max((today.year - oldest.year) * 12 + today.month - oldest.month, 12)
        self.back = max(0, min(self.back + months, limit))
        self.hover = None
        self.fit()
        self.update()
        self.moved.emit()

    def wheelEvent(self, event):
        delta = event.angleDelta().y() or event.angleDelta().x()
        if delta:
            self.scroll(1 if delta > 0 else -1)
        event.accept()      # the page behind stays where it is

    def cell(self, day):
        first = self.month()
        row, column = divmod(first.weekday() + day.day - 1, 7)
        width = (self.width() - 6 * GAP) / 7
        # a pixel aside: the outline of the last column must not be cut
        return QRectF(column * (width + GAP), TOP + row * (CELL + GAP), width, CELL).adjusted(1, 0, -1, 0)

    def dates(self):
        day = self.month()
        month = day.month
        while day.month == month:
            yield day
            day += datetime.timedelta(1)

    def day_at(self, position):
        today = datetime.date.today()
        return next((d for d in self.dates() if d <= today and self.cell(d).contains(position)), None)

    def mouseMoveEvent(self, event):
        day = self.day_at(event.position())
        if day != self.hover:
            self.hover = day
            self.pointed.emit(day)
            self.update()

    def leaveEvent(self, _):
        self.hover = None
        self.pointed.emit(None)
        self.update()

    def paintEvent(self, _):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        small = QFont(self.font())
        small.setPixelSize(11)
        painter.setFont(small)
        painter.setPen(QColor(MUTED))
        width = (self.width() - 6 * GAP) / 7
        for column, name in enumerate(WEEKDAYS):
            painter.drawText(QRectF(column * (width + GAP), 0, width, TOP - 6), Qt.AlignmentFlag.AlignCenter, t(name))

        today = datetime.date.today()
        # shades compare days of all time, so a quiet month does not look as busy as a heavy one
        busiest = max((day.get("tokens", 0) for day in self.days.values()), default=0) or 1
        for day in self.dates():
            box = self.cell(day)
            tokens = self.days.get(day.isoformat(), {}).get("tokens", 0)
            if tokens:
                fill = QColor(ACCENT)
                fill.setAlpha(SHADES[min(int(tokens / busiest * len(SHADES)), len(SHADES) - 1)])
            else:
                fill = QColor(237, 234, 245, 0 if day > today else 18)
            outlined = day in (self.hover, today)
            painter.setPen(QPen(QColor(TEXT), 1.5) if outlined else Qt.PenStyle.NoPen)
            painter.setBrush(fill)
            painter.drawRoundedRect(box, 7, 7)
            painter.setPen(QColor(TEXT if tokens else MUTED))
            painter.drawText(box, Qt.AlignmentFlag.AlignCenter, str(day.day))
