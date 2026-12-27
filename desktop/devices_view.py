"""The sidebar list of the network: a computer opens on a click, every device can be removed."""
import json, time

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import QHBoxLayout, QMessageBox, QVBoxLayout, QWidget

import system
from remote import devices, net, ring
from remote.i18n import t
from widgets import button, clear, icon, label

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
            find = button("", self.find, "close")
            find.setIcon(icon("bell"))
            find.setToolTip(t("Find device"))
            find.setFixedWidth(24)
            find.setStyleSheet("padding: 4px 0;")
            line.addWidget(find)
        drop = button("✕", self.remove, "close")
        drop.setFixedWidth(20)
        drop.setStyleSheet("padding: 4px 0;")
        line.addWidget(drop)
        if member["kind"] == "computer":
            self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, _):
        if self.member["kind"] == "computer":
            self.owner.chosen(self.member)

    def find(self):
        ident = self.member["id"]
        ring.call(ident)
        if not ring.listening(ident):
            QMessageBox.information(self, "longarm", t("The phone is not listening. On the phone open the settings of longarm "
                                                       "and switch on “Ring when the computer asks”; Tailscale has to be on."))
            return
        box = QMessageBox(QMessageBox.Icon.Information, "longarm", t("The phone should be ringing now."), parent=self.window())
        stop = box.addButton(t("Stop ringing"), QMessageBox.ButtonRole.AcceptRole)
        box.addButton(t("Close"), QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() == stop:
            ring.stop(ident)

    def remove(self):
        question = t("Remove “{}” from the network?", self.member["name"])
        if QMessageBox.question(self, "longarm", question) == QMessageBox.StandardButton.Yes:
            net.remove(self.member["id"])
            net.sync_soon()
            self.owner.refresh()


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
