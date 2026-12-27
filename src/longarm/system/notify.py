"""Notifications and calls of the phone, shown on this computer."""
import html

from longarm.core.config import settings
from longarm.core.shell import run
from longarm.core.i18n import t

SERVICE = ("org.freedesktop.Notifications", "/org/freedesktop/Notifications", "org.freedesktop.Notifications")
SHOWN = {}          # key of the phone notification -> id of the desktop one


def show(body):
    key = str(body.get("key", ""))[:200]
    if body.get("removed"):
        shown = SHOWN.pop(key, None)
        if shown:
            run("busctl", "--user", "call", *SERVICE, "CloseNotification", "u", shown)
        return
    call = bool(body.get("call"))
    app = str(body.get("app", ""))[:60]
    who = str(body.get("title", ""))[:120]
    text = str(body.get("text", ""))[:600] if settings()["notify_text"] else ""
    title = t("Call: {} · {}", who, app) if call else f"{who} · {app}"
    # urgency 2 keeps a call on the screen until the phone says it is over
    out = run("busctl", "--user", "call", "--", *SERVICE, "Notify", "susssasa{sv}i",
              "longarm", SHOWN.get(key, "0"), "longarm", title, html.escape(text), "0",
              "2", "desktop-entry", "s", "longarm", "urgency", "y", "2" if call else "1", "0" if call else "-1")
    if out.startswith("u "):
        SHOWN[key] = out.split()[1]
    while len(SHOWN) > 100:
        SHOWN.pop(next(iter(SHOWN)))
