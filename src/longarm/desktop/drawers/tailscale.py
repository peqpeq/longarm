"""Tailscale is the only road from the phone to this computer: check it and help to set it up."""
import json, platform, shutil

from PyQt6.QtCore import QTimer, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QLineEdit

from longarm.desktop import host
from longarm.desktop.ui.drawer import Drawer
from longarm.desktop.ui.widgets import button, label
from longarm.core.i18n import t

PAGE = "https://tailscale.com/download/linux"
ABOUT = {"missing": "Tailscale is not installed. Run these in a terminal, one by one:",
         "stopped": "The Tailscale service is off. The phone cannot reach the computer without it: switch it on.",
         "off": "Tailscale is off. The phone cannot reach the computer without it: switch it on.",
         "login": "Tailscale is running but you are not signed in. Run the command and open the link it prints:"}


def state():
    """missing, stopped (the daemon), login, off (signed in but disconnected) or ready."""
    if not shutil.which("tailscale"):
        return "missing"
    if not host.run("systemctl", "is-active", "tailscaled")[0]:
        return "stopped"
    ok, output = host.run("tailscale", "status", "--json")
    try:
        backend = json.loads(output)["BackendState"] if ok else ""
    except (ValueError, KeyError):
        backend = ""
    return {"Running": "ready", "Stopped": "off"}.get(backend, "login")


def turn_on(found):
    """(succeeded, output). Where root is needed the desktop asks for the password itself."""
    if found == "stopped":
        return host.run("pkexec", "systemctl", "enable", "--now", "tailscaled", timeout=120)
    ok, output = host.run("tailscale", "up", timeout=20)
    return (ok, output) if ok else host.run("pkexec", "tailscale", "up", timeout=120)


def install_command():
    try:
        release = platform.freedesktop_os_release()
    except OSError:
        release = {}
    family = f"{release.get('ID', '')} {release.get('ID_LIKE', '')}".split()
    return "sudo pacman -S tailscale" if "arch" in family else "curl -fsSL https://tailscale.com/install.sh | sh"


def commands(found):
    if found == "off":
        return ["sudo tailscale up"]
    steps = [install_command(), "sudo systemctl enable --now tailscaled", "sudo tailscale up"]
    return steps[{"missing": 0, "stopped": 1, "login": 2}[found]:]


class TailscaleHelp(Drawer):
    title = "Tailscale is needed"

    def __init__(self, window):
        super().__init__(window)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check)
        self.found = "ready"

    def fill(self):
        self.timer.start(2000)
        self.found = state()
        self.column.addWidget(label(t("It is a free private network between your devices: the phone reaches the computer over it from anywhere."), "muted"))
        if self.found == "ready":
            self.column.addWidget(label(t("● Tailscale is connected. You can add devices.")))
            self.column.addStretch()
            self.column.addWidget(button(t("Add a device"), self.go_on, "primary"))
            return
        self.column.addWidget(label(t(ABOUT[self.found])))
        if self.found in ("stopped", "off"):
            self.column.addWidget(button(t("Switch Tailscale on"), self.enable, "primary"))
            self.column.addWidget(label(t("Or by hand in a terminal:"), "muted"))
        for number, command in enumerate(commands(self.found), 1):
            self.column.addWidget(label(f"{number}.", "section"))
            row = QHBoxLayout()
            field = QLineEdit(command)
            field.setReadOnly(True)
            field.setCursorPosition(0)
            row.addWidget(field, 1)
            row.addWidget(button(t("Copy"), lambda command=command: QApplication.clipboard().setText(command)))
            self.column.addLayout(row)
        self.column.addWidget(label(t("Put the Tailscale app on the phone and sign in to the same account."), "muted"))
        self.column.addStretch()
        self.column.addWidget(button(t("Open the instructions on the site"), lambda: QDesktopServices.openUrl(QUrl(PAGE))))

    def enable(self):
        ok, output = turn_on(self.found)
        self.open()
        if not ok:
            self.column.insertWidget(1, label(t("It did not work: {}", output[-200:])))

    def check(self):
        """Redraw as soon as the user has done a step."""
        if state() != self.found:
            self.open()

    def closed(self):
        self.timer.stop()

    def go_on(self):
        self.close_panel()
        self.window().add_phone.open()
