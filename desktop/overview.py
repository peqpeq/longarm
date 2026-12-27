"""First view: quick buttons and the statistics of the assistant."""
from PyQt6.QtCore import QEvent
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QVBoxLayout

import system
from calendar_view import Calendar
from remote import chats, usage
from widgets import Section, button, clear, icon, label, spaced, tile

MONTH_OF = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября",
            "ноября", "декабря"]


class Quick(Section):
    def __init__(self):
        super().__init__("Быстрые действия")
        self.phone = tile(lambda: self.window().add_phone.open())
        self.block = tile(self.toggle_block)
        self.power = tile(self.toggle_service)
        self.restart = tile(lambda: self.act("restart"))
        self.row(self.phone, self.block, self.power, self.restart)
        for made, name, text in ((self.phone, "add", "Добавить телефон"), (self.restart, "restart", "Перезапустить")):
            made.setIcon(icon(name))
            made.setText(text)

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
        self.power.setText("Остановить" if active else "Запустить")
        self.block.setIcon(icon("on" if blocked else "shut"))
        self.block.setText("Открыть доступ" if blocked else "Закрыть доступ")
        name = "primary" if blocked else ""
        if name != self.block.objectName():       # restyle only on a change: polishing resets the font weight
            self.block.setObjectName(name)
            self.block.style().polish(self.block)
            QApplication.sendEvent(self.block, QEvent(QEvent.Type.StyleChange))


class Spending(Section):
    def __init__(self):
        super().__init__("Токены")
        numbers = QHBoxLayout()
        self.values = []
        for caption, name in (("сегодня", "accent"), ("за месяц", "big"), ("всего", "big")):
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
            title = f"{self.day.day} {MONTH_OF[self.day.month - 1]} {self.day.year}"
        else:
            days = [d for date, d in self.days.items() if date.startswith(self.calendar.key())]
            found = {key: sum(d.get(key, 0) for d in days) for key in ("tokens", "requests", "quick", "cost")}
            title = "За месяц"
        self.info.setText(f"{title}: {spaced(found.get('tokens', 0))} токенов · запросов {found.get('requests', 0)}"
                          f" · бесплатных команд {found.get('quick', 0)} · ≈${found.get('cost', 0):.2f}")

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
        super().__init__("По моделям")
        self.list = self.add(label("", "muted"))

    def refresh(self):
        models = sorted(usage.summary()["models"].items(), key=lambda m: -m[1])
        self.list.setText("\n".join(f"{name}: {spaced(tokens)}" for name, tokens in models) or "Пока пусто.")


class Chats(Section):
    def __init__(self):
        super().__init__("Чаты")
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
            self.list.addWidget(label("Открытых чатов нет.", "muted"))
        for chat in listed:
            row = QHBoxLayout()
            row.addWidget(label(chat["title"]), 1)
            row.addWidget(label(spaced(chat["tokens"]), "muted"))
            row.addWidget(button("✕", lambda ident=chat["id"]: self.close_chat(ident), "close"))
            self.list.addLayout(row)

    def close_chat(self, ident):
        chats.close(ident)
        self.refresh()
