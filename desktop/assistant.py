"""Settings of the agent that answers the chat."""
import json, urllib.request

from PyQt6.QtWidgets import QComboBox

from remote import config
from widgets import Section, Segmented, store

AGENTS = [("claude", "Claude"), ("ollama", "Ollama"), ("command", "Команда"), ("none", "Никто")]
ABOUT = {"claude": "Claude Code, в который вы вошли на этом компьютере. Тратит токены.",
         "ollama": "Модель на этом компьютере: бесплатно, нужна установленная Ollama.",
         "command": "Любая программа: читает запрос на входе, печатает ответ.",
         "none": "Только встроенные команды («пауза», «выключи мониторы»…). Бесплатно."}
CLAUDE_MODELS = ["haiku", "sonnet", "opus"]


def ollama_models():
    try:
        url = config.settings()["ollama_url"].rstrip("/") + "/api/tags"
        return [m["name"] for m in json.load(urllib.request.urlopen(url, timeout=1))["models"]]
    except (OSError, ValueError, KeyError):
        return []


class Assistant(Section):
    def __init__(self):
        super().__init__("Помощник в чате", rule=False)
        values = config.settings()
        self.add(Segmented(AGENTS, values["agent"], self.choose))
        self.about = self.label("", "muted")
        self.model_caption = self.label("Модель", "muted")
        self.model = self.add(QComboBox())
        self.model.textActivated.connect(lambda name: store("chat_model", name))
        self.url = self.field("Адрес Ollama", values["ollama_url"], lambda v: store("ollama_url", v))
        self.url_caption = self.column.itemAt(self.column.indexOf(self.url) - 1).widget()
        self.command = self.field("Команда", values["agent_command"], lambda v: store("agent_command", v),
                                  "например: ollama run llama3.1")
        self.command_caption = self.column.itemAt(self.column.indexOf(self.command) - 1).widget()
        self.show_agent(values["agent"])

    def choose(self, agent):
        store("agent", agent)
        self.show_agent(agent)

    def show_agent(self, agent):
        """Only what matters for the chosen agent."""
        self.about.setText(ABOUT.get(agent, ""))
        models = CLAUDE_MODELS if agent == "claude" else ollama_models() if agent == "ollama" else []
        current = config.settings()["chat_model"]
        if models and current not in models:
            current = "sonnet" if agent == "claude" else models[0]
            store("chat_model", current)
        self.model.clear()
        self.model.addItems(models)
        self.model.setCurrentText(current)
        for widget in (self.model, self.model_caption):
            widget.setVisible(bool(models))
        for widget in (self.url, self.url_caption):
            widget.setVisible(agent == "ollama")
        for widget in (self.command, self.command_caption):
            widget.setVisible(agent == "command")
        if agent == "ollama" and not models:
            self.about.setText(ABOUT[agent] + " Сейчас она не отвечает.")
