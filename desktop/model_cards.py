"""The choice of model as cards: what each is good for, which one to take and what it spends."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QWidget

from remote import config, models, usage
from remote.i18n import t
from widgets import clear, label, spaced


def spending(row):
    """What one request costs: your own average, before the first request a typical figure."""
    average, requests = usage.average(row["id"])
    if requests:
        return t("≈ {} tokens per request · your requests: {}", spaced(average), requests)
    return t("≈ {} tokens per request", spaced(row["typical"])) if row["typical"] else ""


class Card(QFrame):
    def __init__(self, row, picked, choose):
        super().__init__()
        self.setObjectName("model_on" if picked else "model")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.row, self.choose = row, choose
        column = QVBoxLayout(self)
        column.setContentsMargins(14, 10, 14, 10)
        column.setSpacing(4)
        head = QHBoxLayout()
        head.addWidget(label(row["title"], "model_name"))
        head.addStretch(1)
        if row["recommended"]:
            head.addWidget(label(t("Recommended"), "badge"))
        column.addLayout(head)
        for text, name in ((t(row["about"]) if row["about"] else "", "muted"), (spending(row), "spent"),
                           (t("{} GB on disk, free to use", f"{row['size'] / 1e9:.1f}") if row["size"] else "", "muted")):
            if text:
                column.addWidget(label(text, name))

    def mousePressEvent(self, _):
        self.choose(self.row["id"])


class ModelCards(QWidget):
    def __init__(self):
        super().__init__()
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(0, 0, 0, 0)
        self.column.setSpacing(8)
        self.agent, self.shown = None, None

    def show_models(self, agent):
        self.agent = agent
        rows, picked = models.catalog(agent), models.chosen(agent)
        state = [(row["id"], spending(row)) for row in rows], picked
        if state == self.shown:
            return
        self.shown = state
        clear(self.column)
        if rows:
            self.column.addWidget(label(t("Model"), "section"))
        for row in rows:
            self.column.addWidget(Card(row, row["id"] == picked, self.choose))
        self.setVisible(bool(rows))

    def choose(self, ident):
        values = config.settings()
        values["models"][self.agent] = ident
        config.save(values)
        self.show_models(self.agent)
