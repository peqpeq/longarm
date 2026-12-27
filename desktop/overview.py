"""First view: quick buttons and the statistics of the assistant."""
from PyQt6.QtCore import QEvent
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QVBoxLayout

import system
from phone import AddPhone
from remote import chats, usage
from widgets import Chart, Section, button, clear, icon, label, spaced, tile


class Quick(Section):
    def __init__(self):
        super().__init__("Быстрые действия")
        self.phone = tile(lambda: AddPhone(self.window()).exec())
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
        self.block.setText("Подключить телефон" if blocked else "Отключить телефон")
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
        self.details = self.add(label("", "muted"))
        self.chart = self.add(Chart())

    def refresh(self):
        data = usage.summary()
        for value, key in zip(self.values, ("today", "month", "total")):
            value.setText(spaced(data[key]["tokens"]))
        today = data["today"]
        self.details.setText(f"Сегодня запросов помощнику: {today['requests']}, бесплатных команд: {today['quick']}. "
                             f"За месяц ≈${data['month']['cost']:.2f}.")
        self.chart.show_days(data["days"])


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
