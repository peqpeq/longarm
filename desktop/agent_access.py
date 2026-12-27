"""What the chosen assistant may do on its own, besides answering with the actions of longarm."""
from PyQt6.QtWidgets import QMessageBox, QVBoxLayout, QWidget

from remote import config
from remote.i18n import t
from widgets import Switch, clear, label

NAMES = {"web": "Search the internet", "read": "Read files", "run": "Ordinary commands (change nothing)",
         "danger": "Dangerous commands (with a fingerprint)"}
# asked before these are switched on
WARNINGS = {
    "read": "The assistant will be able to read any file of your user, keys and passwords in them included, "
            "and what it reads goes to its provider. Allow?",
    "run": "The assistant will run commands that change nothing on its own: look at processes, disks and packages, "
           "start programs. It sees what they print. Allow?",
    "danger": "The assistant will be able to run any command, but only after you confirm each such request on the phone "
              "with a fingerprint or password. Read what it is going to do before confirming. Allow?",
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
        self.column.addWidget(label(t("Without these switches the assistant only controls the computer: sound, windows, apps, "
                                      "music, sleep. Turn on what you want it to do beyond that."), "muted"))

    def change(self, key, on, switch):
        warning = t(WARNINGS.get(key, ""))
        if key == "run" and self.agent == "codex":
            warning = t("ChatGPT reads files with commands, so this lets it read any file of your user as well.") + " " + warning
        if on and key in WARNINGS and QMessageBox.warning(
                self, "longarm", warning, QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            switch.blockSignals(True)
            switch.setChecked(False)
            switch.blockSignals(False)
            return
        values = config.settings()
        values["grants"].setdefault(self.agent, {})[key] = on
        config.save(values)
