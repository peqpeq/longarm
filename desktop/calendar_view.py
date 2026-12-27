"""Tokens per day as a calendar of coloured squares, like the commit graph of GitHub."""
import datetime

from PyQt6.QtCore import QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import QWidget

from widgets import ACCENT, MUTED, TEXT

MONTHS = ["янв", "фев", "мар", "апр", "май", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"]
CELL, GAP, LEFT, TOP = 16, 4, 30, 20
STEP = CELL + GAP
SHADES = (80, 135, 195, 255)      # how solid the purple is, from a quiet day to the busiest one


class Calendar(QWidget):
    """A column is a week. The wheel (or scroll()) goes back in time."""

    pointed = pyqtSignal(object)      # the date under the mouse, or None
    moved = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.days, self.back, self.hover = {}, 0, None
        self.setFixedHeight(TOP + 7 * STEP)
        self.setMouseTracking(True)

    def show_days(self, days):
        if days != self.days:
            self.days = days
            self.update()

    def weeks(self):
        return max((self.width() - LEFT) // STEP, 1)

    def first(self):
        """Monday of the leftmost column."""
        today = datetime.date.today()
        monday = today - datetime.timedelta(today.weekday())
        return monday - datetime.timedelta(weeks=self.weeks() - 1 + self.back)

    def period(self):
        first = self.first() + datetime.timedelta(6)      # as the month names above the grid
        last = min(first + datetime.timedelta(weeks=self.weeks() - 1), datetime.date.today())
        return f"{MONTHS[first.month - 1]} {first.year} — {MONTHS[last.month - 1]} {last.year}"

    def scroll(self, weeks):
        """Positive goes into the past: at least a year back, further while there is data."""
        today = datetime.date.today()
        oldest = min((datetime.date.fromisoformat(d) for d in self.days), default=today)
        limit = max((today - oldest).days // 7 + 1 - self.weeks(), 52)
        self.back = max(0, min(self.back + weeks, limit))
        self.update()
        self.moved.emit()

    def wheelEvent(self, event):
        delta = event.angleDelta().y() or event.angleDelta().x()
        if delta:
            self.scroll(3 if delta > 0 else -3)
        event.accept()      # the page behind stays where it is

    def day_at(self, position):
        column, row = int(position.x() - LEFT) // STEP, int(position.y() - TOP) // STEP
        if position.x() < LEFT or position.y() < TOP or not (0 <= column < self.weeks() and 0 <= row < 7):
            return None
        day = self.first() + datetime.timedelta(weeks=column, days=row)
        return day if day <= datetime.date.today() else None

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

    def resizeEvent(self, _):
        self.moved.emit()

    def paintEvent(self, _):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        small = QFont(self.font())
        small.setPixelSize(11)
        painter.setFont(small)
        painter.setPen(QColor(MUTED))
        for row, name in ((0, "Пн"), (2, "Ср"), (4, "Пт")):
            painter.drawText(QRectF(0, TOP + row * STEP, LEFT, CELL), Qt.AlignmentFlag.AlignVCenter, name)

        first, today = self.first(), datetime.date.today()
        busiest = max((day.get("tokens", 0) for day in self.days.values()), default=0) or 1
        label_end = 0
        for column in range(self.weeks()):
            monday = first + datetime.timedelta(weeks=column)
            x = LEFT + column * STEP
            sunday = monday + datetime.timedelta(6)
            # a month is named above the week it begins in
            if (column == 0 or sunday.day <= 7) and x >= label_end and x + 24 <= self.width():
                painter.setPen(QColor(MUTED))
                painter.drawText(QRectF(x, 0, 40, TOP - 4), Qt.AlignmentFlag.AlignBottom, MONTHS[sunday.month - 1])
                label_end = x + 2 * STEP
            for row in range(7):
                day = monday + datetime.timedelta(row)
                if day > today:
                    break
                tokens = self.days.get(day.isoformat(), {}).get("tokens", 0)
                if tokens:
                    fill = QColor(ACCENT)
                    fill.setAlpha(SHADES[min(int(tokens / busiest * len(SHADES)), len(SHADES) - 1)])
                else:
                    fill = QColor(237, 234, 245, 18)
                outlined = day in (self.hover, today)
                painter.setPen(QPen(QColor(TEXT), 1.5) if outlined else Qt.PenStyle.NoPen)
                painter.setBrush(fill)
                painter.drawRoundedRect(QRectF(x, TOP + row * STEP, CELL, CELL), 4, 4)
