"""Monitors, lock screen, night light, lighting and waking other machines."""
import os, re, subprocess, time

from longarm.core.shell import run
from longarm.core.i18n import t

def monitors(state):
    if state not in ("on", "off"): raise ValueError(t("on or off"))
    run("kscreen-doctor", "--dpms", state)
    time.sleep(0.5)

def monitors_on():
    r = subprocess.run(["kscreen-doctor", "--dpms", "show"], capture_output=True, text=True, timeout=10)
    return ": on" in r.stdout + r.stderr

def night_on():
    get = lambda p: run("busctl", "--user", "get-property", "org.kde.KWin.NightLight", "/org/kde/KWin/NightLight",
                        "org.kde.KWin.NightLight", p).endswith("true")
    return get("enabled") and not get("inhibited")

def night_light():
    """Force the night light on, or turn it off."""
    on = "false" if night_on() else "true"
    cfg = ("kwriteconfig6", "--notify", "--file", "kwinrc", "--group", "NightColor", "--key")
    if on == "true": run(*cfg, "Mode", "Constant")
    run(*cfg, "Active", on)
    time.sleep(1)

def session():
    """Id of the graphical session; the service itself is not part of it."""
    return run("loginctl", "show-user", str(os.getuid()), "-p", "Display", "--value")

def locked():
    return run("busctl", "--user", "call", "org.freedesktop.ScreenSaver", "/ScreenSaver",
               "org.freedesktop.ScreenSaver", "GetActive").endswith("true")

def lock():
    run("loginctl", "lock-session", session())
    time.sleep(0.5)

def unlock():
    """Only reachable with a phone signature; deliberately not a chat action."""
    run("kscreen-doctor", "--dpms", "on")
    run("loginctl", "unlock-session", session())
    time.sleep(0.8)

def away():
    """Leave the PC awake (reachable) but locked, with the screens off."""
    lock()
    time.sleep(2)
    monitors("off")

def lit():
    try: return open(os.path.expanduser("~/.local/state/rgb-light")).read().strip() != "off"
    except OSError: return True

def rgb(state):
    if state not in ("on", "off", "toggle"): raise ValueError(t("on or off"))
    subprocess.run([os.path.expanduser("~/.local/bin/rgb-light"), state], capture_output=True, timeout=90)

def brightness(value):
    """Brightness of the monitors that answer over DDC."""
    value = str(max(0, min(int(float(value)), 100)))
    found = re.findall(r"^Display (\d+)", subprocess.run(["ddcutil", "detect"], capture_output=True, text=True, timeout=30).stdout, re.M)
    if not found: raise ValueError(t("the monitors do not support brightness control"))
    for n in found:
        subprocess.run(["ddcutil", "-d", n, "setvcp", "10", value], timeout=20, check=True, capture_output=True)
