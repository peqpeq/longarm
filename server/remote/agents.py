"""The assistant behind the chat: Claude CLI, a local Ollama model or any command of your own."""
import json, os, shlex, subprocess, urllib.request

from . import usage
from .config import CACHE_DIR, CLAUDE, settings
from .i18n import t


class Session:
    """State of one conversation, as the chat stores it."""

    def __init__(self, claude_id=None, history=()):
        self.claude_id = claude_id
        self.history = [list(pair) for pair in history]      # (user message, answer) for stateless agents


def claude(session, system, message):
    os.makedirs(CACHE_DIR, mode=0o700, exist_ok=True)
    args = [CLAUDE, "-p", "--model", settings()["chat_model"], "--tools", "", "--strict-mcp-config",
            "--setting-sources", "", "--output-format", "json", "--system-prompt", system]
    if session.claude_id:
        args += ["--resume", session.claude_id]
    r = subprocess.run(args, input=message, cwd=CACHE_DIR, capture_output=True, text=True, timeout=110)
    out = json.loads(r.stdout)
    tokens = usage.record_claude(out, settings()["chat_model"])
    if out.get("is_error"):
        session.claude_id = None
        raise ValueError(str(out.get("result"))[:200])
    session.claude_id = out["session_id"]
    return out["result"], tokens


def ollama(session, system, message):
    messages = [{"role": "system", "content": system}]
    for asked, answered in session.history[-6:]:
        messages += [{"role": "user", "content": asked}, {"role": "assistant", "content": answered}]
    messages.append({"role": "user", "content": message})
    body = {"model": settings()["chat_model"], "messages": messages, "stream": False}
    request = urllib.request.Request(settings()["ollama_url"].rstrip("/") + "/api/chat", json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
    out = json.load(urllib.request.urlopen(request, timeout=110))
    tokens = (out.get("prompt_eval_count") or 0) + (out.get("eval_count") or 0)
    usage.record(tokens, model=body["model"])
    return out["message"]["content"], tokens


def command(session, system, message):
    """Any program that reads the prompt on stdin and prints the answer. Its tokens are unknown."""
    argv = shlex.split(settings()["agent_command"])
    if not argv:
        raise ValueError(t("the agent's command is not set"))
    past = "".join(f"{asked}\nAnswer: {answered}\n" for asked, answered in session.history[-4:])
    r = subprocess.run(argv, input=f"{system}\n\n{past}{message}", capture_output=True, text=True, timeout=110)
    if r.returncode:
        raise ValueError(r.stderr.strip()[-200:] or t("the agent failed"))
    usage.record(0)
    return r.stdout.strip(), 0


BACKENDS = {"claude": claude, "ollama": ollama, "command": command}


def answer(session, system, message):
    """Ask the configured agent. Returns (text, tokens spent)."""
    backend = BACKENDS.get(settings()["agent"])
    if not backend:
        raise ValueError(t("the agent is off: only the simple commands work"))
    text, tokens = backend(session, system, message)
    session.history = session.history[-8:] + [(message, text)]
    return text, tokens
