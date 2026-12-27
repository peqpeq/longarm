"""Which agent answers the chat, and how many tokens it has spent."""
from PyQt6.QtWidgets import QComboBox

from remote import config, usage
from widgets import Section, store

NAMES = {"claude": "Claude (Claude Code)", "ollama": "Локальная модель (Ollama)",
         "command": "Своя команда", "none": "Никто: только простые команды"}


class Assistant(Section):
    def __init__(self):
        super().__init__("Помощник в чате")
        values = config.settings()
        self.label("Кто разбирает запросы, которые не распознаны сразу", "muted")
        box = QComboBox()
        box.addItems([NAMES[a] for a in config.AGENTS])
        box.setCurrentIndex(config.AGENTS.index(values["agent"]) if values["agent"] in config.AGENTS else 0)
        box.currentIndexChanged.connect(self.choose)
        self.column.addWidget(box)
        self.model = self.field("Модель", values["chat_model"], lambda v: store("chat_model", v), "sonnet, haiku, llama3.1")
        self.url = self.field("Адрес Ollama", values["ollama_url"], lambda v: store("ollama_url", v))
        self.command = self.field("Команда: читает запрос на входе, печатает ответ", values["agent_command"],
                                  lambda v: store("agent_command", v), "например: ollama run llama3.1")
        self.spent = self.label("")
        self.show_fields(values["agent"])
        self.refresh()

    def choose(self, index):
        agent = config.AGENTS[index]
        store("agent", agent)
        self.show_fields(agent)

    def show_fields(self, agent):
        """Only the fields that matter for the chosen agent; each field has a caption right above it."""
        for field, used in ((self.model, ("claude", "ollama")), (self.url, ("ollama",)), (self.command, ("command",))):
            caption = self.column.itemAt(self.column.indexOf(field) - 1).widget()
            field.setVisible(agent in used)
            caption.setVisible(agent in used)

    def refresh(self):
        totals = usage.summary()
        lines = []
        for key, name in (("today", "Сегодня"), ("month", "За месяц"), ("total", "Всего")):
            p = totals[key]
            tokens = f"{p['tokens']:,}".replace(",", " ")
            lines.append(f"{name}: {tokens} токенов, запросов {p['requests']}, ≈${p['cost']:.2f}")
        self.spent.setText("\n".join(lines))
