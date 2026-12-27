"""Volume and audio outputs."""
import re

from longarm.core.config import SINK, SOURCE
from longarm.core.shell import run

def volume(step):
    run("wpctl", "set-volume", "-l", "1.0", SINK, step)

def level():
    """Current volume as words for the assistant."""
    out = run("wpctl", "get-volume", SINK)
    found = re.search(r"([\d.]+)", out)
    return (f"volume {round(float(found[1]) * 100)}%" if found else "volume unknown") + (", muted" if "MUTED" in out else "")

def sinks():
    """Audio outputs as (id, short name, selected)."""
    part = run("wpctl", "status").split("Audio", 1)[-1].split("Sinks:", 1)[-1].split("Sources:", 1)[0]
    found = []
    for star, num, name in re.findall(r"(\*?)\s+(\d+)\. (.+?)\s+\[vol", part):
        monitor = re.search(r"\[(.+)\]", name)
        short = monitor[1] if monitor else re.sub(r"\s+(Аналоговый|Цифровой|Analog|Digital)\b.*", "", name)
        found.append((num, short.strip(), bool(star)))
    return found

def next_output():
    found = sinks()
    if len(found) < 2: return
    now = next((i for i, x in enumerate(found) if x[2]), 0)
    run("wpctl", "set-default", found[(now + 1) % len(found)][0])

def toggle_mute():
    run("wpctl", "set-mute", SINK, "toggle")

def toggle_mic():
    run("wpctl", "set-mute", SOURCE, "toggle")

def mic_volume(value):
    run("wpctl", "set-volume", "-l", "1.0", SOURCE, f"{max(0, min(int(float(value)), 100))}%")
