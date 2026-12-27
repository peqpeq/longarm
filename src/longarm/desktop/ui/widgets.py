"""The look of the phone app on the desktop: colours and the building blocks of the pages."""
from PyQt6.QtCore import QByteArray, QEvent, QObject, QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import (QFrame, QAbstractButton, QButtonGroup, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                             QScrollArea, QSizePolicy, QToolButton, QVBoxLayout, QWidget)

from longarm.core import config

BG, TEXT, MUTED, ACCENT, PICKED = "#141119", "#EDEAF5", "#8A8699", "#7C4DFF", "rgba(124,77,255,61)"
OUTLINE = "rgba(237,234,245,28)"
SURFACE = "rgba(237,234,245,11)"      # filled controls and cards, instead of heavy outlines
SIDE = "#0F0D14"

# line icons drawn like the logo: thick strokes with round ends, on a 24x24 grid
ICONS = {
    "send": '<path d="M12 16V4M7 9l5-5 5 5M5 20h14"/>',
    "bell": '<path d="M6 16v-5a6 6 0 0 1 12 0v5l2 2H4zM10 21h4"/>',
    "copy": '<rect x="9" y="9" width="11" height="11" rx="2.5"/><path d="M5 15V6a2 2 0 0 1 2-2h9"/>',
    "check": '<path d="M5 13l4 4L19 7"/>',
    "phone": '<rect x="6" y="3" width="12" height="18" rx="3"/><path d="M11 17h2"/>',
    "monitor": '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M9 20h6M12 16v4"/>',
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
QWidget {{ color: {TEXT}; font-size: 14px; font-family: "Space Grotesk", "Onest"; }}
QWidget#root, QDialog {{ background: {BG}; }}
QScrollArea, QWidget#body {{ background: transparent; }}
QToolTip {{ background: {SIDE}; border: 1px solid {OUTLINE}; }}
QLabel#muted {{ color: {MUTED}; }}
QFrame#banner {{ background: #241B3F; border: 1px solid {ACCENT}; border-radius: 16px; }}
QFrame#card {{ background: #1A1721; border: 1px solid rgba(237,234,245,14); border-radius: 18px; }}
QSlider::groove:horizontal {{ height: 6px; background: {OUTLINE}; border-radius: 3px; }}
QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 3px; }}
QSlider::handle:horizontal {{ background: {TEXT}; width: 16px; margin: -5px 0; border-radius: 8px; }}
QFrame#step, QFrame#step_done {{ background: rgba(237,234,245,10); border: 1px solid {OUTLINE}; border-radius: 14px; }}
QFrame#step_done {{ border-color: rgba(92,214,138,90); }}
QLabel#mark, QLabel#mark_done {{ background: {PICKED}; border-radius: 11px; font-size: 12px; qproperty-alignment: AlignCenter; }}
QLabel#mark_done {{ background: rgba(92,214,138,50); color: #5CD68A; }}
QFrame#terminal {{ background: #0B0A10; border: 1px solid rgba(124,77,255,70); border-radius: 10px; }}
QLabel#command, QLabel#prompt {{ font-family: monospace; font-size: 12px; padding: 5px 0; }}
QLabel#prompt {{ color: {ACCENT}; font-weight: bold; }}
QPushButton#copy {{ border: none; border-radius: 7px; padding: 4px; min-width: 18px; min-height: 18px; }}
QPushButton#copy:hover {{ background: {PICKED}; }}
QFrame#model, QFrame#model_on {{ background: rgba(237,234,245,10); border: 1px solid {OUTLINE}; border-radius: 14px; }}
QFrame#model:hover {{ border-color: rgba(124,77,255,130); }}
QFrame#model_on {{ background: rgba(124,77,255,38); border: 1px solid {ACCENT}; }}
QLabel#model_name {{ font-size: 15px; font-weight: 600; }}
QLabel#badge {{ background: rgba(92,214,138,40); color: #5CD68A; border-radius: 8px; padding: 2px 8px; font-size: 11px; }}
QLabel#spent {{ color: #B39DFF; font-size: 12px; }}
QProgressBar#left, QProgressBar#low {{ border: none; border-radius: 4px; background: rgba(237,234,245,25); }}
QProgressBar#left::chunk {{ background: {ACCENT}; border-radius: 4px; }}
QProgressBar#low::chunk {{ background: #FF5A67; border-radius: 4px; }}
QLabel#limit {{ color: {MUTED}; font-size: 12px; }}
QLabel#warning {{ color: #FFB86B; font-size: 12px; }}
QLabel#online {{ color: #5CD68A; }}
QFrame#plate_on {{ background: rgba(70,200,120,46); border: 1px solid #46C878; border-radius: 14px; }}
QFrame#plate_off {{ background: rgba(255,90,103,46); border: 1px solid #FF5A67; border-radius: 14px; }}
QLabel#title {{ font-size: 24px; font-weight: 700; margin-bottom: 4px; }}
QLabel#section {{ color: {TEXT}; font-size: 14px; font-weight: 700; margin: 0 0 4px 0; }}
QLabel#big {{ font-size: 28px; font-weight: 700; }}
QLabel#accent {{ font-size: 28px; font-weight: 700; color: #9C7BFF; }}
QLabel#code {{ font-size: 44px; font-weight: 700; letter-spacing: 6px; }}
QWidget#side {{ background: {SIDE}; }}
QWidget#drawer {{ background: {SIDE}; border-left: 2px solid {OUTLINE}; }}
QPushButton {{ background: {SURFACE}; border: 1px solid {OUTLINE}; border-radius: 12px; padding: 7px 16px; min-height: 18px;
               font-weight: 600; outline: none; }}
QPushButton:hover {{ border-color: {ACCENT}; background: rgba(124,77,255,30); }}
QPushButton:checked, QPushButton#primary {{ background: {ACCENT}; border-color: {ACCENT}; }}
QPushButton#tab {{ background: transparent; border: none; border-radius: 14px; padding: 11px 16px; color: {MUTED};
                  text-align: left; }}
QPushButton#tab:hover {{ color: {TEXT}; }}
QPushButton#tab:checked {{ background: {PICKED}; color: {TEXT}; }}
QPushButton#close {{ background: transparent; border: none; padding: 4px 8px; color: {MUTED}; }}
QPushButton#close:hover {{ color: {TEXT}; }}
QToolButton {{ background: #1A1721; border: 1px solid rgba(237,234,245,14); border-radius: 16px; padding: 12px 6px 9px 6px;
               font-size: 12px; font-weight: 600; outline: none; }}
QToolButton:hover {{ border-color: {ACCENT}; background: rgba(124,77,255,40); }}
QToolButton#primary {{ background: {ACCENT}; border-color: {ACCENT}; }}
QLineEdit, QComboBox {{ background: {SURFACE}; border: 1px solid {OUTLINE}; border-radius: 12px; padding: 7px 12px; min-height: 20px; }}
QLineEdit:focus, QComboBox:hover {{ border-color: {ACCENT}; }}
QComboBox::drop-down {{ border: none; width: 28px; }}
QComboBox QAbstractItemView {{ background: {BG}; border: 1px solid {OUTLINE}; selection-background-color: {ACCENT}; outline: none; }}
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
    made.setIconSize(QSize(22, 22))
    made.setMinimumHeight(70)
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


class Section(QFrame):
    """A card with a small heading."""

    def __init__(self, title):
        super().__init__()
        self.setObjectName("card")
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(18, 14, 18, 16)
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


def page_of(body):
    """Make any widget a scrollable view."""
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    body.setObjectName("body")
    area.setWidget(body)
    area.viewport().setAutoFillBackground(False)
    body.setAutoFillBackground(False)
    return area


def page(title, *rows):
    """A scrollable view: a title, then rows; a row is one section or a list of columns of sections."""
    body = QWidget()
    body.setObjectName("body")
    column = QVBoxLayout(body)
    column.setContentsMargins(24, 18, 24, 20)
    column.setSpacing(12)
    column.addWidget(label(title, "title"))
    for row in rows:
        if isinstance(row, QWidget):
            column.addWidget(row)
            continue
        columns = QHBoxLayout()
        columns.setSpacing(12)
        for sections in row:
            stack = QVBoxLayout()
            stack.setSpacing(12)
            for section in sections:
                stack.addWidget(section)
            stack.addStretch()
            columns.addLayout(stack, 1)
        column.addLayout(columns)
    column.addStretch()
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setWidget(body)
    area.viewport().setAutoFillBackground(False)
    body.setAutoFillBackground(False)
    return area
