"""The look of the phone app on the desktop: colours and the building blocks of the pages."""
from PyQt6.QtCore import QByteArray, QEvent, QObject, QPointF, QRectF, QSize, Qt
from PyQt6.QtGui import QBrush, QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import (QAbstractButton, QButtonGroup, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                             QScrollArea, QSizePolicy, QToolButton, QVBoxLayout, QWidget)

from remote import config

BG, TEXT, MUTED, ACCENT, PICKED = "#141119", "#EDEAF5", "#8A8699", "#7C4DFF", "rgba(124,77,255,61)"
OUTLINE = "rgba(237,234,245,46)"
SIDE = "#0F0D14"

# line icons drawn like the logo: thick strokes with round ends, on a 24x24 grid
ICONS = {
    "add": '<rect x="5" y="3" width="11" height="18" rx="3"/><path d="M19 8v6M16 11h6"/>',
    "shut": '<rect x="6" y="3" width="12" height="18" rx="3"/><path d="M3 3l18 18"/>',
    "on": '<rect x="6" y="3" width="12" height="18" rx="3"/><path d="M11 17h2"/>',
    "stop": '<path d="M12 3v8"/><path d="M7 6a8 8 0 1 0 10 0"/>',
    "start": '<path d="M8 5l11 7-11 7z"/>',
    "restart": '<path d="M20 12a8 8 0 1 1-2.5-5.8"/><path d="M19 3v4h-4"/>',
    "stats": '<path d="M5 20v-7M12 20V5M19 20v-10"/>',
    "settings": '<path d="M4 7h9M17 7h3M4 17h3M11 17h9"/><circle cx="15" cy="7" r="2"/><circle cx="9" cy="17" r="2"/>',
}

STYLE = f"""
QWidget {{ background: {BG}; color: {TEXT}; font-size: 14px; }}
QLabel {{ background: transparent; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#title {{ font-size: 28px; font-weight: 700; }}
QLabel#section {{ color: {ACCENT}; font-size: 13px; font-weight: 700; margin: 14px 0 6px 0; }}
QLabel#big {{ font-size: 36px; font-weight: 700; }}
QLabel#accent {{ font-size: 36px; font-weight: 700; color: {ACCENT}; }}
QLabel#code {{ font-size: 44px; font-weight: 700; letter-spacing: 6px; }}
QWidget#side, QWidget#side QLabel {{ background: {SIDE}; }}
QPushButton {{ border: 2px solid {OUTLINE}; border-radius: 16px; padding: 8px 16px; min-height: 18px; font-weight: 600; }}
QPushButton:hover {{ border-color: {ACCENT}; }}
QPushButton:checked, QPushButton#primary {{ background: {ACCENT}; border-color: {ACCENT}; }}
QPushButton#tab {{ background: transparent; border: none; border-radius: 14px; padding: 11px 16px; color: {MUTED};
                  text-align: left; }}
QPushButton#tab:hover {{ color: {TEXT}; }}
QPushButton#tab:checked {{ background: {PICKED}; color: {TEXT}; }}
QPushButton#close {{ border: none; padding: 4px 8px; color: {MUTED}; }}
QToolButton {{ border: 2px solid {OUTLINE}; border-radius: 22px; padding: 16px 6px 12px 6px; font-size: 13px;
               font-weight: 600; }}
QToolButton:hover {{ border-color: {ACCENT}; background: rgba(124,77,255,24); }}
QToolButton#primary {{ background: {ACCENT}; border-color: {ACCENT}; }}
QLineEdit, QComboBox {{ border: 2px solid {OUTLINE}; border-radius: 16px; padding: 7px 14px; min-height: 20px; }}
QLineEdit:focus, QComboBox:hover {{ border-color: {ACCENT}; }}
QComboBox::drop-down {{ border: none; width: 28px; }}
QComboBox QAbstractItemView {{ border: 1px solid {OUTLINE}; selection-background-color: {ACCENT}; outline: none; }}
QScrollArea {{ border: none; }}
QScrollBar:vertical {{ width: 8px; background: transparent; }}
QScrollBar::handle:vertical {{ background: rgba(237,234,245,50); border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical, QScrollBar::add-page:vertical,
QScrollBar::sub-page:vertical {{ height: 0; background: none; }}
"""


def icon(name, color=TEXT, size=64):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
           f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>')
    picture = QPixmap(size, size)
    picture.fill(Qt.GlobalColor.transparent)
    painter = QPainter(picture)
    QSvgRenderer(QByteArray(svg.encode())).render(painter)
    painter.end()
    return QIcon(picture)


def tile(action):
    """A large square button: icon above its caption."""
    made = QToolButton()
    made.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
    made.setIconSize(QSize(30, 30))
    made.setMinimumHeight(96)
    made.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    made.setCursor(Qt.CursorShape.PointingHandCursor)
    made.clicked.connect(lambda _: action())
    return made


class Weights(QObject):
    """Variable fonts: Qt picks the weight of Space Grotesk only when the axis is set on each widget."""

    def eventFilter(self, widget, event):
        if event.type() in (QEvent.Type.Polish, QEvent.Type.StyleChange) and isinstance(widget, QWidget):
            font = widget.font()
            font.setVariableAxis(QFont.Tag(b"wght"), float(font.weight()))
            widget.setFont(font)
        return False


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

    def __init__(self, title):
        super().__init__()
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(0, 0, 0, 0)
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


def short(number):
    """19 640 -> "19,6к": short enough to stand above a point."""
    if number < 1000:
        return str(number)
    return f"{number / 1000:.1f}".rstrip("0").rstrip(".").replace(".", ",") + "к"


class Chart(QWidget):
    """Tokens per day drawn like a temperature forecast: a smooth line, points and their values."""

    TOP, BOTTOM = 26, 24      # room for the values above and the dates below

    def __init__(self):
        super().__init__()
        self.days = []
        self.setMinimumHeight(190)
        self.setMouseTracking(True)

    def show_days(self, days):
        if days != self.days:
            self.days = days
            self.update()

    def mouseMoveEvent(self, event):
        if self.days:
            day = self.days[min(int(event.position().x() * len(self.days) / max(self.width(), 1)), len(self.days) - 1)]
            self.setToolTip(f"{day['date'][8:]}.{day['date'][5:7]}: {spaced(day['tokens'])} токенов")

    def points(self):
        step = self.width() / len(self.days)
        floor = self.height() - self.BOTTOM
        top = max(day["tokens"] for day in self.days) or 1
        return [QPointF(step * (n + 0.5), floor - 6 - (floor - 6 - self.TOP) * day["tokens"] / top)
                for n, day in enumerate(self.days)]

    def paintEvent(self, _):
        if not self.days:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        points, floor = self.points(), self.height() - self.BOTTOM
        line = QPainterPath(points[0])
        for start, end in zip(points, points[1:]):
            # both handles are level with their point: the curve never dips below a day's value
            middle = (start.x() + end.x()) / 2
            line.cubicTo(QPointF(middle, start.y()), QPointF(middle, end.y()), end)

        area = QPainterPath(line)
        area.lineTo(points[-1].x(), floor)
        area.lineTo(points[0].x(), floor)
        area.closeSubpath()
        fade = QLinearGradient(0, self.TOP, 0, floor)
        fade.setColorAt(0, QColor(124, 77, 255, 110))
        fade.setColorAt(1, QColor(124, 77, 255, 0))
        painter.fillPath(area, QBrush(fade))
        painter.strokePath(line, QPen(QColor(ACCENT), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))

        small = QFont(self.font())
        small.setPixelSize(11)
        painter.setFont(small)
        for n, (point, day) in enumerate(zip(points, self.days)):
            today = n == len(self.days) - 1
            painter.setPen(QPen(QColor(ACCENT), 2))
            painter.setBrush(QColor(TEXT if today else BG))
            painter.drawEllipse(point, 5 if today else 3.5, 5 if today else 3.5)
            if day["tokens"]:
                painter.setPen(QColor(TEXT))
                painter.drawText(QRectF(point.x() - 30, point.y() - 22, 60, 14), Qt.AlignmentFlag.AlignCenter,
                                 short(day["tokens"]))
            painter.setPen(QColor(TEXT if today else MUTED))
            painter.drawText(QRectF(point.x() - 30, floor + 6, 60, 16), Qt.AlignmentFlag.AlignCenter, day["date"][8:])


def page(title, *rows):
    """A scrollable view: a title, then rows; a row is one section or a list of columns of sections."""
    body = QWidget()
    column = QVBoxLayout(body)
    column.setContentsMargins(32, 22, 32, 24)
    column.addWidget(label(title, "title"))
    for row in rows:
        if isinstance(row, QWidget):
            column.addWidget(row)
            continue
        columns = QHBoxLayout()
        columns.setSpacing(36)
        for sections in row:
            stack = QVBoxLayout()
            for section in sections:
                stack.addWidget(section)
            stack.addStretch()
            columns.addLayout(stack, 1)
        column.addLayout(columns)
    column.addStretch()
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setWidget(body)
    return area
