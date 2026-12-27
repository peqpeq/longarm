"""First view: quick buttons and the statistics of the assistant."""
from PyQt6.QtCore import QEvent
from PyQt6.QtWidgets import QApplication, QFileDialog, QHBoxLayout, QMessageBox, QVBoxLayout

import system
from calendar_view import Calendar
from remote import chats, outbox, ring, usage
from widgets import Section, button, clear, icon, label, spaced, tile
from remote.i18n import t
from remote.models import title

MONTH_OF = ["{} January {}", "{} February {}", "{} March {}", "{} April {}", "{} May {}", "{} June {}",
            "{} July {}", "{} August {}", "{} September {}", "{} October {}", "{} November {}", "{} December {}"]


class Quick(Section):
    def __init__(self):
        super().__init__(t("Quick actions"))
        self.phone = tile(lambda: self.window().add_phone.open())
        self.block = tile(self.toggle_block)
        self.power = tile(self.toggle_service)
        self.restart = tile(lambda: self.act("restart"))
        self.send = tile(self.send_files)
        self.ring = tile(self.find_phone)
        self.row(self.phone, self.send, self.ring)
        self.row(self.block, self.power, self.restart)
        # the tiles are cards themselves
        self.setObjectName("flat")
        self.title.hide()
        self.column.setContentsMargins(0, 0, 0, 0)
        self.column.setSpacing(8)
        for made, name, text in ((self.phone, "add", t("Add a device")), (self.restart, "restart", t("Restart")),
                                 (self.send, "send", t("Send to phone")),
                                 (self.ring, "bell", t("Find device"))):
            made.setIcon(icon(name))
            made.setText(text)

    def send_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, t("Files for the phone"))
        if paths and outbox.add(paths):
            QMessageBox.information(self, "longarm", t("Open the “Share” tab on the phone to take the files ({})",
                                                       len(paths)))

    def find_phone(self):
        ring.call()
        QMessageBox.information(self, "longarm", t("The phone should be ringing now.") if ring.listening() else
                                t("The phone is not listening. On the phone open the settings of longarm and switch on "
                                  "“Ring when the computer asks”; Tailscale has to be on."))

    def act(self, verb):
        system.service(verb)
        self.refresh()

    def toggle_service(self):
        self.act("stop" if system.active() else "start")

    def toggle_block(self):
        system.toggle_block()
        self.refresh()

    def refresh(self):
        active, blocked = system.active(), system.blocked()
        self.power.setIcon(icon("stop" if active else "start"))
        self.power.setText(t("Stop") if active else t("Start"))
        self.block.setIcon(icon("on" if blocked else "shut"))
        self.block.setText(t("Allow access") if blocked else t("Close access"))
        name = "primary" if blocked else ""
        if name != self.block.objectName():       # restyle only on a change: polishing resets the font weight
            self.block.setObjectName(name)
            self.block.style().polish(self.block)
            QApplication.sendEvent(self.block, QEvent(QEvent.Type.StyleChange))


class Spending(Section):
    def __init__(self):
        super().__init__(t("Tokens"))
        numbers = QHBoxLayout()
        self.values = []
        for caption, name in ((t("today"), "accent"), (t("this month"), "big"), (t("in total"), "big")):
            cell = QVBoxLayout()
            cell.setSpacing(0)
            value = label("0", name)
            cell.addWidget(value)
            cell.addWidget(label(caption, "muted"))
            numbers.addLayout(cell, 1)
            self.values.append(value)
        self.column.addLayout(numbers)
        head = QHBoxLayout()
        self.info = label("", "muted")
        self.period = label("", "muted")
        self.period.setWordWrap(False)
        head.addWidget(self.info, 1)
        head.addWidget(self.period)
        self.calendar = Calendar()
        head.addWidget(button("‹", lambda: self.calendar.scroll(1), "close"))
        head.addWidget(button("›", lambda: self.calendar.scroll(-1), "close"))
        self.column.addLayout(head)
        self.add(self.calendar)
        self.days, self.day = {}, None
        self.calendar.pointed.connect(self.point)
        self.calendar.moved.connect(self.turned)

    def turned(self):
        self.day = None
        self.period.setText(self.calendar.period())
        self.describe()

    def point(self, day):
        self.day = day
        self.describe()

    def describe(self):
        """The day under the mouse, or the whole month on screen."""
        if self.day:
            found = self.days.get(self.day.isoformat(), {})
            title = t(MONTH_OF[self.day.month - 1], self.day.day, self.day.year) + ": "
        else:
            days = [d for date, d in self.days.items() if date.startswith(self.calendar.key())]
            found = {key: sum(d.get(key, 0) for d in days) for key in ("tokens", "requests", "quick", "cost")}
            title = ""      # the month is named next to the arrows
        self.info.setText(title + t("{} tokens · requests {} · free commands {} · ≈${}", spaced(found.get("tokens", 0)),
                                    found.get("requests", 0), found.get("quick", 0), f"{found.get('cost', 0):.2f}"))

    def refresh(self):
        data = usage.summary()
        for value, key in zip(self.values, ("today", "month", "total")):
            value.setText(spaced(data[key]["tokens"]))
        self.days = usage.load()
        self.calendar.show_days(self.days)
        self.period.setText(self.calendar.period())
        self.describe()


class Models(Section):
    def __init__(self):
        super().__init__(t("By model"))
        self.list = self.add(label("", "muted"))

    def refresh(self):
        used = sorted(usage.summary()["models"].items(), key=lambda m: -m[1])
        lines = []
        for name, tokens in used:
            average, requests = usage.average(name)
            each = " · " + t("≈ {} tokens per request", spaced(average)) if requests else ""
            lines.append(f"{title(name)}: {spaced(tokens)}{each}")
        self.list.setText("\n".join(lines) or t("Nothing yet."))


class Chats(Section):
    def __init__(self):
        super().__init__(t("Chats"))
        self.list = QVBoxLayout()
        self.column.addLayout(self.list)
        self.shown = None

    def refresh(self):
        listed = sorted(chats.listing(), key=lambda c: -c["updated"])
        if listed == self.shown:
            return
        self.shown = listed
        clear(self.list)
        if not listed:
            self.list.addWidget(label(t("No open chats."), "muted"))
        for chat in listed:
            row = QHBoxLayout()
            row.addWidget(label(chat["title"]), 1)
            row.addWidget(label(spaced(chat["tokens"]), "muted"))
            row.addWidget(button("✕", lambda ident=chat["id"]: self.close_chat(ident), "close"))
            self.list.addLayout(row)

    def close_chat(self, ident):
        chats.close(ident)
        self.refresh()
