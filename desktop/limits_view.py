"""Statistics: what is left of the Claude and ChatGPT subscriptions."""
from PyQt6.QtWidgets import QProgressBar, QVBoxLayout

from remote import limits
from remote.i18n import t
from widgets import Section, clear, label
from work import in_background

PERIODS = {"5h": "5 hours", "week": "week"}


def read_all():
    return [(name, limits.read(agent)) for agent, name in (("claude", "Claude"), ("codex", "ChatGPT"))]


class Limits(Section):
    def __init__(self):
        super().__init__(t("Limit left"))
        self.list = QVBoxLayout()
        self.list.setSpacing(6)
        self.column.addLayout(self.list)
        self.shown, self.busy = None, False
        self.list.addWidget(label("…", "muted"))

    def refresh(self):
        if not self.busy and (self.isVisible() or self.shown is None):
            self.busy = True
            in_background(self, read_all, self.show_limits)

    def show_limits(self, found, error):
        self.busy = False
        if found is None or found == self.shown:
            return
        self.shown = found
        clear(self.list)
        for name, rows in found:
            for row in rows:
                self.list.addWidget(label(t("{} · {}: {}% left, renews {}", name, t(PERIODS[row["window"]]),
                                            row["left"], row["resets"])))
                bar = QProgressBar()
                bar.setObjectName("low" if row["left"] < 20 else "left")
                bar.setTextVisible(False)
                bar.setFixedHeight(8)
                bar.setValue(row["left"])
                self.list.addWidget(bar)
        if not any(rows for _, rows in found):
            self.list.addWidget(label(t("Sign in to Claude Code or Codex to see it."), "muted"))
