"""The building blocks of the rules."""
from longarm.core.config import me
from longarm.core.i18n import t
from longarm.system.actions import act


def do(kind, arg=""):
    return lambda m: act({"action": kind, "arg": m[arg] if isinstance(arg, int) else arg})


def confirm(kind):
    ask = lambda m: {"reply": t("Please confirm"), "confirm": [{"target": me(), "action": kind}]}
    ask.confirms = True
    return ask


def state(kind, on, is_on):
    return lambda m: None if is_on() == on else act({"action": kind, "arg": "on" if on else "off"})


def said(text):
    return {"reply": text}
