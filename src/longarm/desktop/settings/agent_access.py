"""What the chosen assistant may do on its own, besides answering with the actions of longarm."""
from PyQt6.QtWidgets import QFrame, QMessageBox, QVBoxLayout, QWidget

from longarm.core import config
from longarm.core.i18n import t
from longarm.desktop.ui.widgets import Switch, clear, label

# switch: (name, what it gives, in everyday words)
NAMES = {"web": ("Search the internet", "Weather, prices, news and answers that need a look online."),
         "read": ("Read your files", "It can open a file and tell what is in it. What it reads goes to its provider."),
         "run": ("Look around the computer", "What takes up the disk, what is running, what is installed. Changes nothing."),
         "danger": ("Change the computer", "Install, delete, send and so on. Every time you first see the command on the "
                                           "phone and confirm it with a fingerprint.")}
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
        self.column.setSpacing(8)
        self.agent = None

    def show_access(self, agent):
        if agent == self.agent:
            return
        self.agent = agent
        clear(self.column)
        if agent not in config.TOOL_AGENTS:
            return
        self.column.addWidget(label(t("Access for this assistant"), "section"))
        self.column.addWidget(label(t("Sound, windows, apps, music and sleep it controls anyway. Allow more if you need it:"),
                                    "muted"))
        granted = config.access(agent)
        for key, (name, hint) in NAMES.items():
            block = QFrame()
            block.setObjectName("step")
            inside = QVBoxLayout(block)
            inside.setContentsMargins(14, 6, 14, 10)
            inside.setSpacing(0)
            switch = Switch(t(name), granted[key], lambda on: None)
            switch.toggled.connect(lambda on, key=key, switch=switch: self.change(key, on, switch))
            inside.addWidget(switch)
            inside.addWidget(label(t(hint), "limit"))
            self.column.addWidget(block)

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
