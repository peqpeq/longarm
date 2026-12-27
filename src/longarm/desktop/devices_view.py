"""The sidebar list of the network: a computer opens on a click, every device can be removed."""
import json, time

from PyQt6.QtCore import QSize, Qt, QTimer
from PyQt6.QtWidgets import QHBoxLayout, QMessageBox, QVBoxLayout, QWidget

from longarm.desktop import host
from longarm.network import devices, net
from longarm.core.i18n import t
from longarm.desktop.ui.widgets import button, clear, icon, label

ONLINE = 40      # seconds since the last request while a phone counts as connected


def peers():
    """Tailscale address -> (name, online)."""
    ok, output = host.run("tailscale", "status", "--json")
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
    """(member, state, is online) for every other device, computers first."""
    known, asked, now = peers(), devices.load(), int(time.time())
    found = []
    for m in sorted(net.alive(), key=lambda m: (m["kind"] != "computer", m["name"])):
        if m["id"] == net.me():
            continue
        if m["kind"] == "computer":
            online = known.get(m.get("address"), ("", False))[1]
            state = t("online") if online else t("offline")
        else:
            at = asked.get(m["id"])
            online = bool(at) and now - at < ONLINE
            state = t("connected") if online else ago(now - at) if at else t("offline")
        found.append((m, state, online))
    return found


class Row(QWidget):
    def __init__(self, member, state, online, owner):
        super().__init__()
        self.member, self.owner = member, owner
        # actions run after the click is over, and belong to the list: a row is rebuilt while a dialog is open
        line = QHBoxLayout(self)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(6)
        image = label()
        image.setFixedWidth(20)
        image.setPixmap(icon("monitor" if member["kind"] == "computer" else "phone").pixmap(QSize(18, 18)))
        line.addWidget(image)
        names = QVBoxLayout()
        names.setSpacing(0)
        title = label(member["name"])
        title.setWordWrap(False)
        names.addWidget(title)
        names.addWidget(label(state, "online" if online else "muted"))
        line.addLayout(names, 1)
        if member["kind"] == "phone":
            find = button("", lambda: QTimer.singleShot(0, lambda: owner.find(member)), "close")
            find.setIcon(icon("bell"))
            find.setToolTip(t("Find device"))
            find.setFixedWidth(24)
            find.setStyleSheet("padding: 4px 0;")
            line.addWidget(find)
        drop = button("✕", lambda: QTimer.singleShot(0, lambda: owner.remove(member)), "close")
        drop.setFixedWidth(20)
        drop.setStyleSheet("padding: 4px 0;")
        line.addWidget(drop)
        if member["kind"] == "computer":
            self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, _):
        if self.member["kind"] == "computer":
            self.owner.chosen(self.member)


class Devices(QWidget):
    def __init__(self, chosen):
        super().__init__()
        self.chosen = chosen
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(0, 0, 0, 0)
        self.column.setSpacing(6)
        self.shown = None

    def refresh(self):
        found = listing()
        key = [(m["id"], m["name"], state, online) for m, state, online in found]
        if key == self.shown:
            return
        self.shown = key
        clear(self.column)
        self.column.addWidget(label(t("Devices"), "section"))
        if not found:
            self.column.addWidget(label(t("No devices yet"), "muted"))
        for member, state, online in found[:7]:
            self.column.addWidget(Row(member, state, online, self))

    def find(self, member):
        self.window().banner.ring(member)

    def remove(self, member):
        question = t("Remove “{}” from the network?", member["name"])
        if QMessageBox.question(self, "longarm", question) == QMessageBox.StandardButton.Yes:
            net.remove(member["id"])
            net.sync_soon()
            self.refresh()
