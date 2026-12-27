"""Questions about the computer, the clipboard and messages."""
import os

from longarm.assistant.commands.basics import said
from longarm.core.i18n import t
from longarm.system.actions import act
from longarm.system.media import media
from longarm.system.screen import clip_get
from longarm.system.status import cpu
from longarm.system.windows import windows


def tell_status(m):
    mem = dict(line.split(":", 1) for line in open("/proc/meminfo"))
    kb = lambda key: int(mem[key].split()[0])
    used = round(100 * (1 - kb("MemAvailable") / kb("MemTotal")))
    return said(t("CPU {}%, memory {}%, {} GB free on disk", cpu(), used, free_space()))


def free_space():
    import os, shutil
    return shutil.disk_usage(os.path.expanduser("~")).free // 2**30


def tell_playing(m):
    now = media()
    return said(now["title"] + ("" if now["playing"] else " ⏸") if now["title"] else t("Nothing is playing"))


def tell_windows(m):
    return said("\n".join(f"• {w['title'][:50] or w['app']}" for w in windows()[:12]) or t("No open windows"))


def tell_clipboard(m):
    return said(clip_get().get("text") or t("The computer's clipboard is empty"))


def to_clipboard(m):
    act({"action": "clipboard", "arg": m[1]})


def message(m):
    act({"action": "notify", "arg": m[1]})


def help_text(m):
    return said("\n".join([
        t("Free commands, for example:"),
        t("• pause, next, louder, volume 40, mute, headphones, speakers"),
        t("• close window, minimize, full screen, window left, next desktop, all windows"),
        t("• open steam, close telegram, open youtube"),
        t("• lock, monitors off, only the right monitor, night light on, cinema mode"),
        t("• performance mode, change layout, screenshot"),
        t("• what is playing, status, open windows"),
        t("• find file report, open 2, send 2 to the phone"),
        t("• in 10 minutes pause, cancel timers"),
    ]))
