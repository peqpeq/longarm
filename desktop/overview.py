"""First view: quick buttons and the statistics of the assistant."""
import os

from PyQt6.QtWidgets import QGridLayout, QHBoxLayout, QVBoxLayout

import system
from phone import AddPhone
from remote import chats, config, usage
from widgets import Chart, Section, button, clear, label, spaced


class Quick(Section):
    def __init__(self):
        super().__init__("Быстрые действия", rule=False)
        self.state = self.add(label("", "muted"))
        grid = QGridLayout()
        self.phone = button("Добавить телефон", lambda: AddPhone(self.window()).exec(), "tile")
        self.block = button("", self.toggle_block, "tile")
        self.power = button("", self.toggle_service, "tile")
        self.restart = button("Перезапустить службу", lambda: self.act("restart"), "tile")
        for n, made in enumerate((self.phone, self.block, self.power, self.restart)):
            grid.addWidget(made, n // 2, n % 2)
        self.column.addLayout(grid)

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
        paired = os.path.exists(config.PHONE_KEY)
        self.state.setText(("● Служба работает" if active else "○ Служба остановлена")
                           + (" · телефон отключён" if blocked else " · телефон привязан" if paired else ""))
        self.power.setText("Остановить службу" if active else "Запустить службу")
        self.block.setText("Подключить телефон" if blocked else "Отключить телефон")
        self.block.setObjectName("primary" if blocked else "tile")
        self.block.style().polish(self.block)


class Spending(Section):
    def __init__(self):
        super().__init__("Токены за сегодня")
        self.today = self.add(label("0", "big"))
        self.details = self.add(label("", "muted"))
        self.chart = self.add(Chart())
        self.totals = self.add(label(""))

    def refresh(self):
        data = usage.summary()
        today, month, total = data["today"], data["month"], data["total"]
        self.today.setText(spaced(today["tokens"]))
        self.details.setText(f"запросов помощнику: {today['requests']} · бесплатных команд: {today['quick']}"
                             f" · ≈${today['cost']:.2f}")
        self.chart.show_days(data["days"])
        lines = [f"За месяц: {spaced(month['tokens'])} (≈${month['cost']:.2f})",
                 f"Всего: {spaced(total['tokens'])} (≈${total['cost']:.2f})"]
        lines += [f"{name}: {spaced(tokens)}" for name, tokens in sorted(data["models"].items(), key=lambda m: -m[1])]
        self.totals.setText("\n".join(lines))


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
