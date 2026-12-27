"""Cheap chat: the local model handles plain commands, everything else goes to the main assistant."""
import json, re

from longarm.assistant import agents, models, usage
from longarm.system.actions import PLAIN, WITH_ARGUMENT
from longarm.core.config import settings

ACTIONS = {*PLAIN, *WITH_ARGUMENT, "play", "scene", "screenshot", "unlock", "focus_window", "close_window",
           "minimize_window", "maximize_window", "move_window"}
ESCALATE = """
You are the first, small assistant: you only carry out plain commands with the actions above. For a question, a search for
facts, writing, anything vague or anything you are not sure about, answer only {"escalate":true}."""


def wanted():
    values = settings()
    return values["cheap"] and values["agent"] in ("claude", "codex", "command") and bool(models.ollama_installed())


def plan(answer):
    """The local model's plan if it is one to carry out: a JSON with known actions only."""
    found = re.search(r"\{.*\}", answer, re.S)
    try:
        read = json.loads(found[0])
        steps = read["steps"]
        if read.get("escalate") or not steps or any(step.get("action") not in ACTIONS for step in steps):
            return None
        return read
    except (TypeError, ValueError, KeyError, AttributeError):
        return None


def attempt(session, system, message):
    """The answer as text, or None when the main assistant should take over."""
    trial = agents.Session(history=session.history)
    try:
        answer, _ = agents.ollama(trial, system + ESCALATE, message, free=True, timeout=40)
    except (OSError, ValueError, KeyError):
        return None
    if not plan(answer):
        return None
    usage.record_quick()
    return answer
