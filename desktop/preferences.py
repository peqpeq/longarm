"""Second view: the settings."""
import os, sys
from pathlib import Path

from PyQt6.QtWidgets import QComboBox, QFileDialog, QMessageBox

import system
from assistant import Assistant
from computers import Computers
from remote import config, i18n
from widgets import Section, Switch, store
from remote.i18n import t

FEATURES = {
    "screen": "Show the screen",
    "input": "Control the mouse and keyboard",
    "clipboard": "Shared clipboard",
    "files": "Receive files",
    "power": "Sleep, reboot, shut down",
    "chat": "Chat with the assistant",
    "notifications": "Phone notifications and calls",
}


class Permissions(Section):
    def __init__(self):
        super().__init__(t("What the phone may do"))
        values = config.settings()
        for feature, text in FEATURES.items():
            self.add(Switch(t(text), values["allow"][feature], lambda on, feature=feature: self.allow(feature, on)))
        self.add(Switch(t("Show the text of notifications"), values["notify_text"],
                        lambda on: store("notify_text", on)))
        self.downloads = self.field(t("Where files from the phone go"), values["downloads"],
                                    lambda v: store("downloads", v))
        self.buttons((t("Choose a folder"), self.choose_folder))

    def allow(self, feature, on):
        values = config.settings()
        values["allow"][feature] = on
        config.save(values)

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, t("Folder for files from the phone"))
        if folder:
            self.downloads.setText(folder)
            store("downloads", folder)


class Access(Section):
    def __init__(self):
        super().__init__(t("Access"))
        self.unpair, = self.buttons((t("Unpair the fingerprint key"), self.unpair_phone))
        if system.firewall_present():
            self.label(t("If the phone cannot reach the computer, open the port (asks for a password)."), "muted")
            self.buttons((t("Open the port for Tailscale"), self.open_port))
        self.refresh()

    def unpair_phone(self):
        question = t("Unpair the phone's key? The next phone that sends a key is paired instead.")
        if QMessageBox.question(self, "longarm", question) == QMessageBox.StandardButton.Yes:
            Path(config.PHONE_KEY).unlink(missing_ok=True)
            self.refresh()

    def open_port(self):
        ok, output = system.open_port()
        QMessageBox.information(self, "longarm", t("The port is open.") if ok else t("It did not work:\n{}", output[-300:]))

    def refresh(self):
        self.unpair.setEnabled(os.path.exists(config.PHONE_KEY))


class Language(Section):
    def __init__(self):
        super().__init__(t("Language"))
        codes = ["", *i18n.LANGUAGES]
        box = self.add(QComboBox())
        box.addItems([t("System language"), *i18n.LANGUAGES.values()])
        box.setCurrentIndex(codes.index(config.settings()["language"]) if config.settings()["language"] in codes else 0)
        box.activated.connect(lambda n: self.choose(codes[n]))

    def choose(self, code):
        store("language", code)
        system.run("systemctl", "--user", "try-restart", system.SERVICE)
        os.execv(sys.executable, [sys.executable, *sys.argv])      # every text on screen changes


def columns():
    """The two columns of the settings view."""
    return [Assistant(), Permissions()], [Computers(), Access(), Language()]
