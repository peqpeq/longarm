"""The sidebar list of devices: phones that have been here and the other computers."""
import json, time

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

import system
from remote import config, devices
from remote.i18n import t
from widgets import clear, icon, label

ONLINE = 40      # seconds since the last request while a phone counts as connected


def peers():
    """Tailscale address -> (name, online)."""
    ok, output = system.run("tailscale", "status", "--json")
    try:
        found = json.loads(output)["Peer"].values() if ok else []
    except (ValueError, KeyError, AttributeError):
        found = []
    return {a: (p.get("HostName", ""), p.get("Online", False)) for p in found for a in p.get("TailscaleIPs") or []}


def ago(seconds):
    if seconds < 3600:
        return t("{} min ago", max(seconds // 60, 1))
    if seconds < 86400:
        return t("{} h ago", seconds // 3600)
    return t("{} d ago", seconds // 86400)


def listing():
    """(picture, name, state, is online) for every device."""
    known, now = peers(), int(time.time())
    computers = config.settings()["computers"]
    taken = {c.get("address") for c in computers}
    found = []
    for address, at in sorted(devices.load().items(), key=lambda entry: -entry[1]):
        if address not in taken:
            online = now - at < ONLINE
            found.append(("phone", known.get(address, ("", False))[0] or address,
                          t("connected") if online else ago(now - at), online))
    for c in computers:
        online = known.get(c.get("address"), ("", False))[1]
        found.append(("monitor", c.get("name") or c.get("id", ""), t("online") if online else t("offline"), online))
    return found


class Devices(QWidget):
    def __init__(self):
        super().__init__()
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(0, 0, 0, 0)
        self.column.setSpacing(6)
        self.shown = None

    def refresh(self):
        found = listing()
        if found == self.shown:
            return
        self.shown = found
        clear(self.column)
        head = label(t("Devices"), "section")
        self.column.addWidget(head)
        if not found:
            self.column.addWidget(label(t("No devices yet"), "muted"))
        for picture, name, state, online in found[:6]:
            row = QWidget()
            line = QHBoxLayout(row)
            line.setContentsMargins(4, 0, 0, 0)
            line.setSpacing(10)
            image = label()
            image.setFixedWidth(20)
            image.setPixmap(icon(picture).pixmap(QSize(18, 18)))
            line.addWidget(image)
            names = QVBoxLayout()
            names.setSpacing(0)
            title = label(name)
            title.setWordWrap(False)
            names.addWidget(title)
            names.addWidget(label(state, "online" if online else "muted"))
            line.addLayout(names, 1)
            self.column.addWidget(row)
