"""The choice of model as cards: what each is good for, which one to take and what it spends."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QWidget

from longarm.assistant import limits, models, usage
from longarm.core import config
from longarm.core.i18n import t
from longarm.desktop.ui.widgets import clear, label, spaced
from longarm.desktop.ui.work import in_background


def spending(row):
    """What one request costs: your own average, before the first request a typical figure."""
    average, requests = usage.average(row["id"])
    if requests:
        return t("≈ {} tokens per request · your requests: {}", spaced(average), requests)
    return t("≈ {} tokens per request", spaced(row["typical"])) if row["typical"] else ""


class Card(QFrame):
    def __init__(self, row, picked, choose, rows):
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
        own = limits.of_model(rows, row["id"])
        left = "  ·  ".join(t("{}: {}% left", t("5 hours" if r["window"] == "5h" else "week"), r["left"]) for r in own)
        if any(limits.trouble(r) for r in own):
            column.addWidget(label("⚠ " + left, "warning"))
            left = ""
        for text, name in ((left, "limit"), (t(row["about"]) if row["about"] else "", "muted"), (spending(row), "spent"),
                           (t("{} GB on disk, free to use", f"{row['size'] / 1e9:.1f}") if row["size"] else "", "muted")):
            if text:
                column.addWidget(label(text, name))

    def mousePressEvent(self, _):
        self.choose(self.row["id"])


class ModelCards(QWidget):
    def __init__(self, heading="Model"):
        super().__init__()
        self.heading = heading
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(0, 0, 0, 0)
        self.column.setSpacing(8)
        self.agent, self.shown = None, None
        self.limits, self.asking = {}, set()

    def show_models(self, agent):
        self.agent = agent
        rows, picked = models.catalog(agent), models.chosen(agent)
        known = self.limits.get(agent, [])
        if agent in ("claude", "codex") and agent not in self.asking:      # asking starts a program: in background
            self.asking.add(agent)
            in_background(self, lambda: limits.read(agent), lambda found, error: self.got_limits(agent, found))
        state = [(row["id"], spending(row)) for row in rows], picked, [r["left"] for r in known]
        if state == self.shown:
            return
        self.shown = state
        clear(self.column)
        if rows:
            self.column.addWidget(label(t(self.heading), "section"))
        for row in rows:
            self.column.addWidget(Card(row, row["id"] == picked, self.choose, known))
        self.setVisible(bool(rows))

    def got_limits(self, agent, found):
        self.asking.discard(agent)
        if found and found != self.limits.get(agent):
            self.limits[agent] = found
            if agent == self.agent:
                self.show_models(agent)

    def choose(self, ident):
        values = config.settings()
        values["models"][self.agent] = ident
        config.save(values)
        self.show_models(self.agent)
