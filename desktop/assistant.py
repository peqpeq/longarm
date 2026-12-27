"""Settings of the agent that answers the chat."""
import json, urllib.request

from PyQt6.QtWidgets import QComboBox

from remote import config
from widgets import Section, store
from agent_setup import AgentSetup
from agent_access import AgentAccess
from remote.i18n import t

AGENTS = [("claude", "Claude"), ("codex", "ChatGPT"), ("ollama", "Ollama"), ("command", "Command"), ("none", "Nobody")]
ABOUT = {"claude": "Claude Code you are signed in to on this computer. Spends tokens.",
         "codex": "ChatGPT through the Codex CLI signed in on this computer (codex login).",
         "ollama": "A model on this computer: free, Ollama has to be installed.",
         "command": "Any program: reads the request on stdin, prints the answer.",
         "none": "Only the built-in commands (“pause”, “turn off monitors”…). Free."}
CLAUDE_MODELS = ["haiku", "sonnet", "opus"]


def ollama_models():
    try:
        url = config.settings()["ollama_url"].rstrip("/") + "/api/tags"
        return [m["name"] for m in json.load(urllib.request.urlopen(url, timeout=1))["models"]]
    except (OSError, ValueError, KeyError):
        return []


class Assistant(Section):
    def __init__(self):
        super().__init__(t("Chat assistant"))
        values = config.settings()
        keys = [key for key, _ in AGENTS]
        chooser = self.add(QComboBox())
        chooser.addItems([t(name) for _, name in AGENTS])
        chooser.setCurrentIndex(keys.index(values["agent"]) if values["agent"] in keys else 0)
        chooser.activated.connect(lambda n: self.choose(keys[n]))
        self.about = self.label("", "muted")
        self.model_caption = self.label(t("Model"), "muted")
        self.model = self.add(QComboBox())
        self.model.textActivated.connect(lambda name: store("chat_model", name))
        self.url = self.field(t("Ollama address"), values["ollama_url"], lambda v: store("ollama_url", v))
        self.url_caption = self.column.itemAt(self.column.indexOf(self.url) - 1).widget()
        self.command = self.field(t("Command"), values["agent_command"], lambda v: store("agent_command", v),
                                  t("for example: ollama run llama3.1"))
        self.command_caption = self.column.itemAt(self.column.indexOf(self.command) - 1).widget()
        self.setup = self.add(AgentSetup())
        self.access = self.add(AgentAccess())
        self.models = []
        self.show_agent(values["agent"])

    def choose(self, agent):
        store("agent", agent)
        self.show_agent(agent)

    def refresh(self):
        """Notice what was installed in a terminal meanwhile."""
        if not self.isVisible():
            return
        agent = config.settings()["agent"]
        if agent == "ollama" and ollama_models() != self.models:
            self.show_agent(agent)
        else:
            self.setup.show_steps(agent, self.models)

    def show_agent(self, agent):
        """Only what matters for the chosen agent."""
        self.about.setText(t(ABOUT.get(agent, "")))
        models = CLAUDE_MODELS if agent == "claude" else ollama_models() if agent == "ollama" else []
        self.models = models
        self.setup.show_steps(agent, models)
        self.access.show_access(agent)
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
            self.about.setText(t(ABOUT[agent]) + " " + t("It is not answering now."))
