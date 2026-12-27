"""What it takes to make the chosen assistant work, step by step, with the commands and what is already done."""
import os, platform, shutil

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QFrame, QHBoxLayout, QVBoxLayout, QWidget

from remote import config
from remote.i18n import t
from widgets import button, clear, label

MODEL = "qwen3.5:4b"      # fits an 8 GB video card with room to spare


def arch():
    try:
        release = platform.freedesktop_os_release()
    except OSError:
        return False
    return "arch" in f"{release.get('ID', '')} {release.get('ID_LIKE', '')}".split()


def ollama_package():
    if shutil.which("nvidia-smi"):
        return "ollama-cuda"
    return "ollama-rocm" if os.path.exists("/dev/kfd") else "ollama"


def steps(agent, models):
    """(what to do, command, is it done) for the agent; models are what Ollama already has."""
    home = os.path.expanduser
    if agent == "claude":
        return [(t("Install Claude Code"), "curl -fsSL https://claude.ai/install.sh | bash", os.path.exists(config.CLAUDE)),
                (t("Sign in: start it once and follow the link"), "claude",
                 os.path.exists(home("~/.claude/.credentials.json")))]
    if agent == "codex":
        install = "sudo pacman -S openai-codex" if arch() else "npm install -g @openai/codex"
        return [(t("Install Codex CLI"), install, os.path.exists(config.CODEX)),
                (t("Sign in to your ChatGPT account"), "codex login", os.path.exists(home("~/.codex/auth.json")))]
    if agent == "ollama":
        install = f"sudo pacman -S {ollama_package()}" if arch() else "curl -fsSL https://ollama.com/install.sh | sh"
        return [(t("Install Ollama"), install, bool(shutil.which("ollama"))),
                (t("Start it, now and after every reboot"), "sudo systemctl enable --now ollama", bool(models) or running()),
                (t("Download a model"), f"ollama pull {MODEL}", bool(models))]
    return []


def running():
    """Is Ollama answering?"""
    import urllib.request
    try:
        urllib.request.urlopen(config.settings()["ollama_url"].rstrip("/") + "/api/version", timeout=0.5).close()
        return True
    except (OSError, ValueError):
        return False


class Step(QFrame):
    def __init__(self, number, title, command, done):
        super().__init__()
        self.setObjectName("step_done" if done else "step")
        column = QVBoxLayout(self)
        column.setContentsMargins(12, 10, 12, 10)
        column.setSpacing(6)
        head = QHBoxLayout()
        head.setSpacing(8)
        mark = label("✓" if done else str(number), "mark_done" if done else "mark")
        mark.setFixedSize(22, 22)
        head.addWidget(mark)
        head.addWidget(label(title, "muted" if done else ""), 1)
        column.addLayout(head)
        if done:      # nothing left to type
            return
        line = QHBoxLayout()
        line.setSpacing(8)
        line.addWidget(label(command, "command"), 1)
        self.copy = button(t("Copy"), lambda: self.copied(command), "small")
        line.addWidget(self.copy)
        column.addLayout(line)

    def copied(self, command):
        QApplication.clipboard().setText(command)
        self.copy.setText("✓")
        QTimer.singleShot(1200, lambda: self.copy.setText(t("Copy")))


class AgentSetup(QWidget):
    def __init__(self):
        super().__init__()
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(0, 4, 0, 0)
        self.column.setSpacing(8)
        self.shown = None

    def show_steps(self, agent, models):
        """Redrawn only when something was done or another agent was chosen."""
        found = steps(agent, models)
        if found == self.shown:
            return
        self.shown = found
        clear(self.column)
        for number, step in enumerate(found, 1):
            self.column.addWidget(Step(number, *step))
        if found and all(done for _, _, done in found):
            self.column.addWidget(label(t("● Ready to use"), "online"))
