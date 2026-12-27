"""What the chosen assistant may do on its own, besides answering with the actions of longarm."""
from PyQt6.QtWidgets import QMessageBox, QVBoxLayout, QWidget

from remote import config
from remote.i18n import t
from widgets import Switch, clear, label

NAMES = {"web": "Search the internet", "read": "Read files", "run": "Run commands and change files"}
# asked before these are switched on
WARNINGS = {
    "read": "The assistant will be able to read any file of your user, keys and passwords in them included, "
            "and what it reads goes to its provider. Allow?",
    "run": "The assistant will run commands as your user without asking each time: it can delete or send files. "
           "A request from the phone, or text hidden in a window title or a web page, can steer it. Allow?",
}


class AgentAccess(QWidget):
    def __init__(self):
        super().__init__()
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(0, 4, 0, 0)
        self.column.setSpacing(4)
        self.agent = None

    def show_access(self, agent):
        if agent == self.agent:
            return
        self.agent = agent
        clear(self.column)
        if agent not in config.TOOL_AGENTS:
            return
        self.column.addWidget(label(t("Access for this assistant"), "section"))
        granted = config.access(agent)
        for key, name in NAMES.items():
            switch = Switch(t(name), granted[key], lambda on: None)
            switch.toggled.connect(lambda on, key=key, switch=switch: self.change(key, on, switch))
            self.column.addWidget(switch)
        self.column.addWidget(label(t("Everything is off at first: then it can only use the actions of longarm."), "muted"))

    def change(self, key, on, switch):
        if on and key in WARNINGS and QMessageBox.warning(
                self, "longarm", t(WARNINGS[key]), QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            switch.blockSignals(True)
            switch.setChecked(False)
            switch.blockSignals(False)
            return
        values = config.settings()
        values["grants"].setdefault(self.agent, {})[key] = on
        config.save(values)
