"""Tailscale is the only road from the phone to this computer: check it and help to set it up."""
import json, platform, shutil

from PyQt6.QtCore import QTimer, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QLineEdit

import system
from drawer import Drawer
from widgets import button, label

PAGE = "https://tailscale.com/download/linux"
ABOUT = {"missing": "Tailscale не установлен. Выполните в терминале по очереди:",
         "stopped": "Служба Tailscale выключена. Без неё телефон не достанет до компьютера: включите её.",
         "off": "Tailscale выключен. Без него телефон не достанет до компьютера: включите его.",
         "login": "Tailscale запущен, но вы не вошли. Выполните команду и откройте ссылку, которую она покажет:"}


def state():
    """missing, stopped (the daemon), login, off (signed in but disconnected) or ready."""
    if not shutil.which("tailscale"):
        return "missing"
    if not system.run("systemctl", "is-active", "tailscaled")[0]:
        return "stopped"
    ok, output = system.run("tailscale", "status", "--json")
    try:
        backend = json.loads(output)["BackendState"] if ok else ""
    except (ValueError, KeyError):
        backend = ""
    return {"Running": "ready", "Stopped": "off"}.get(backend, "login")


def turn_on(found):
    """(succeeded, output). Where root is needed the desktop asks for the password itself."""
    if found == "stopped":
        return system.run("pkexec", "systemctl", "enable", "--now", "tailscaled", timeout=120)
    ok, output = system.run("tailscale", "up", timeout=20)
    return (ok, output) if ok else system.run("pkexec", "tailscale", "up", timeout=120)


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
    title = "Нужен Tailscale"

    def __init__(self, window):
        super().__init__(window)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check)
        self.found = "ready"

    def fill(self):
        self.timer.start(2000)
        self.found = state()
        self.column.addWidget(label("Это бесплатная частная сеть между вашими устройствами: по ней телефон "
                                    "достаёт до компьютера из любого места.", "muted"))
        if self.found == "ready":
            self.column.addWidget(label("● Tailscale подключён. Можно добавлять телефон."))
            self.column.addStretch()
            self.column.addWidget(button("Добавить телефон", self.go_on, "primary"))
            return
        self.column.addWidget(label(ABOUT[self.found]))
        if self.found in ("stopped", "off"):
            self.column.addWidget(button("Включить Tailscale", self.enable, "primary"))
            self.column.addWidget(label("Или вручную в терминале:", "muted"))
        for number, command in enumerate(commands(self.found), 1):
            self.column.addWidget(label(f"{number}.", "section"))
            row = QHBoxLayout()
            field = QLineEdit(command)
            field.setReadOnly(True)
            field.setCursorPosition(0)
            row.addWidget(field, 1)
            row.addWidget(button("Копировать", lambda command=command: QApplication.clipboard().setText(command)))
            self.column.addLayout(row)
        self.column.addWidget(label("На телефоне поставьте приложение Tailscale и войдите в тот же аккаунт.", "muted"))
        self.column.addStretch()
        self.column.addWidget(button("Открыть инструкцию на сайте", lambda: QDesktopServices.openUrl(QUrl(PAGE))))

    def enable(self):
        ok, output = turn_on(self.found)
        self.open()
        if not ok:
            self.column.insertWidget(1, label(f"Не получилось: {output[-200:]}"))

    def check(self):
        """Redraw as soon as the user has done a step."""
        if state() != self.found:
            self.open()

    def closed(self):
        self.timer.stop()

    def go_on(self):
        self.close_panel()
        self.window().add_phone.open()
