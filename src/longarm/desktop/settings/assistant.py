"""Settings of the agent that answers the chat."""
from PyQt6.QtWidgets import QComboBox

from longarm.core import config
from longarm.desktop.ui.widgets import Section, store
from longarm.desktop.settings.agent_setup import AgentSetup, running
from longarm.desktop.settings.agent_access import AgentAccess
from longarm.desktop.settings.model_cards import ModelCards
from longarm.assistant.models import ollama_models
from longarm.core.i18n import t

# (agent, whether the local model takes the plain commands first, name)
MODES = [("claude", True, "Claude + local"), ("claude", False, "Claude"), ("codex", True, "ChatGPT + local"),
         ("codex", False, "ChatGPT"), ("ollama", False, "Ollama"), ("command", True, "Command + local"),
         ("command", False, "Command"), ("none", False, "Nobody")]
WITH_LOCAL = {agent for agent, local, _ in MODES if local}
ABOUT = {"claude": "Claude Code you are signed in to on this computer. Spends tokens.",
         "codex": "ChatGPT through the Codex CLI signed in on this computer (codex login).",
         "ollama": "A model on this computer: free, Ollama has to be installed.",
         "command": "Any program: reads the request on stdin, prints the answer.",
         "none": "Only the built-in commands (“pause”, “turn off monitors”…). Free."}


class Assistant(Section):
    def __init__(self):
        super().__init__(t("Chat assistant"))
        values = config.settings()
        chooser = self.add(QComboBox())
        chooser.addItems([t(name) for _, _, name in MODES])
        chooser.setCurrentIndex(self.mode(values))
        chooser.activated.connect(lambda n: self.choose(*MODES[n][:2]))
        self.about = self.label("", "muted")
        self.cards = self.add(ModelCards())
        self.url = self.field(t("Ollama address"), values["ollama_url"], lambda v: store("ollama_url", v))
        self.url_caption = self.column.itemAt(self.column.indexOf(self.url) - 1).widget()
        self.command = self.field(t("Command"), values["agent_command"], lambda v: store("agent_command", v),
                                  t("for example: ollama run llama3.1"))
        self.command_caption = self.column.itemAt(self.column.indexOf(self.command) - 1).widget()
        self.setup = self.add(AgentSetup())
        self.access = self.add(AgentAccess())
        self.cheap_note = self.label(t("Plain commands are done by the model on this computer for free; questions and "
                                       "anything unclear go to the assistant chosen above."), "muted")
        self.local_cards = self.add(ModelCards("Local model for plain commands"))
        self.local_setup = self.add(AgentSetup())
        self.models = []
        self.show_agent(values["agent"])

    @staticmethod
    def mode(values):
        """The line of MODES the settings stand for."""
        wanted = values["agent"], bool(values["cheap"]) and values["agent"] in WITH_LOCAL
        return next((n for n, (agent, local, _) in enumerate(MODES) if (agent, local) == wanted), 0)

    def choose(self, agent, local):
        store("agent", agent)
        store("cheap", local)
        self.show_agent(agent)

    def show_cheap(self, agent):
        """With the local model first: which one, and what it still needs."""
        on = agent in WITH_LOCAL and config.settings()["cheap"]
        self.cheap_note.setVisible(on)
        self.local_cards.setVisible(False)
        self.local_setup.setVisible(on)
        if on:
            found = ollama_models()
            self.local_cards.show_models("ollama")
            self.local_cards.setVisible(bool(found))
            self.local_setup.show_steps("ollama", found)

    def refresh(self):
        """Notice what was installed in a terminal meanwhile."""
        if not self.isVisible():
            return
        agent = config.settings()["agent"]
        self.show_cheap(agent)
        self.cards.show_models(agent)
        if agent == "ollama" and ollama_models() != self.models:
            self.show_agent(agent)
        else:
            self.setup.show_steps(agent, self.models)

    def show_agent(self, agent):
        """Only what matters for the chosen agent."""
        self.about.setText(t(ABOUT.get(agent, "")))
        self.models = models = ollama_models() if agent == "ollama" else []
        self.setup.show_steps(agent, models)
        self.access.show_access(agent)
        self.cards.show_models(agent)
        self.show_cheap(agent)
        for widget in (self.url, self.url_caption):
            widget.setVisible(agent == "ollama")
        for widget in (self.command, self.command_caption):
            widget.setVisible(agent == "command")
        if agent == "ollama" and not models and not running():
            self.about.setText(t(ABOUT[agent]) + " " + t("It is not answering now."))
