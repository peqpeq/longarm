"""What is left of the subscription of the assistant in use, compactly, with warnings."""
from PyQt6.QtWidgets import QHBoxLayout, QProgressBar, QVBoxLayout, QWidget

from longarm.assistant import limits, models
from longarm.core import config
from longarm.core.i18n import t
from longarm.desktop.ui.widgets import Section, clear, label
from longarm.desktop.ui.work import in_background

PERIODS = {"5h": "5 hours", "week": "week"}
NAMES = {"claude": "Claude", "codex": "ChatGPT"}


def line(row):
    """One limit on one line: period, thin bar, what is left and until when."""
    made = QWidget()
    across = QHBoxLayout(made)
    across.setContentsMargins(0, 0, 0, 0)
    across.setSpacing(10)
    period = label(t(PERIODS[row["window"]]), "limit")
    period.setFixedWidth(62)
    across.addWidget(period)
    bar = QProgressBar()
    bar.setObjectName("low" if limits.trouble(row) else "left")
    bar.setTextVisible(False)
    bar.setFixedSize(180, 4)
    bar.setValue(row["left"])
    across.addWidget(bar)
    rest = label(t("{}% left · until {}", row["left"], row["resets"]), "limit")
    rest.setWordWrap(False)
    across.addWidget(rest)
    across.addStretch(1)
    return made


class Limits(Section):
    """On the home page: only the assistant and the model that answer now."""

    def __init__(self):
        super().__init__(t("Limit left"))
        self.list = QVBoxLayout()
        self.list.setSpacing(4)
        self.column.addLayout(self.list)
        self.shown, self.busy = None, False
        self.setVisible(config.settings()["agent"] in NAMES)

    def refresh(self):
        agent = config.settings()["agent"]
        if agent not in NAMES:
            self.setVisible(False)
            return
        if not self.busy:
            self.busy = True
            model = models.chosen(agent)
            in_background(self, lambda: (agent, model, limits.of_model(limits.read(agent), model)), self.show_limits)

    def show_limits(self, found, error):
        self.busy = False
        if found is None or found == self.shown:
            return
        self.shown = found
        agent, model, rows = found
        self.setVisible(bool(rows))
        name = models.title(model) if model else NAMES[agent]
        self.title.setText(f"{t('Limit left')} · {name}")
        clear(self.list)
        for row in rows:
            self.list.addWidget(line(row))
        for row in rows:
            if limits.trouble(row):
                self.list.addWidget(label("⚠ " + limits.warning(NAMES[agent], row), "warning"))
