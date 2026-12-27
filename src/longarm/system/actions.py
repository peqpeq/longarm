"""Everything the phone can trigger. Nothing outside these lists is ever executed."""
import re

from longarm.system import audio, media, power, screen, windows
from longarm.core.config import require
from longarm.core.shell import later, run, spawn
from longarm.system import discord
from longarm.core.i18n import t

def system(verb):
    require("power")
    later("systemctl", verb)


def clipboard(text):
    require("clipboard")
    screen.clip_set(text)


BUTTONS = {
    "/output": audio.next_output,
    "/mute": audio.toggle_mute,
    "/mic-mute": audio.toggle_mic,
    "/vol-up": lambda: audio.volume("5%+"),
    "/vol-down": lambda: audio.volume("5%-"),
    "/monitors-off": lambda: power.monitors("off"),
    "/monitors-on": lambda: power.monitors("on"),
    "/night": power.night_light,
    "/rgb": lambda: power.rgb("toggle"),
    "/lock": power.lock,
    "/away": power.away,
    "/sleep": lambda: system("suspend"),
    "/reboot": lambda: system("reboot"),
    "/poweroff": lambda: system("poweroff"),
    "/pause": media.pause,
    **{f"/{word}": lambda word=word: media.control(word) for word in ("next", "prev", "back", "fwd", "stop")},
}


def open_url(url):
    if not re.match(r"https?://", url or ""):
        raise ValueError(t("an http(s) link is needed"))
    spawn("xdg-open", url)


def launch(app):
    if app not in windows.apps():
        raise ValueError(t("there is no such app"))
    spawn("gtk-launch", app)


def show_desktop():
    run("busctl", "--user", "call", "org.kde.kglobalaccel", "/component/kwin",
        "org.kde.kglobalaccel.Component", "invokeShortcut", "s", "Show Desktop")


# chat actions that take an argument
WITH_ARGUMENT = {
    "open_url": open_url,
    "launch": launch,
    "spotify": lambda arg: media.spotify(arg.strip()),
    "volume": lambda arg: audio.volume(f"{max(0, min(int(float(arg)), 100))}%"),
    "mic_volume": audio.mic_volume,
    "music_volume": media.music_volume,
    "brightness": power.brightness,
    "monitors": power.monitors,
    "rgb": power.rgb,
    "clipboard": clipboard,
    "notify": lambda arg: run("notify-send", "--", t("Phone"), arg),
    "discord_join": discord.join,
    "discord_call": discord.call,
    "discord_mute": discord.mute,
}

# chat actions without one
PLAIN = {
    "stop_video": media.stop_video,
    "show_desktop": show_desktop,
    "discord_leave": discord.leave,
    "night_light": power.night_light,
    "mute": audio.toggle_mute,
    "mic_mute": audio.toggle_mic,
    **{kind: BUTTONS["/" + kind] for kind in ("pause", "next", "prev", "back", "fwd", "stop", "output",
                                               "lock", "away", "sleep", "reboot", "poweroff")},
}


def act(request):
    kind, arg = request.get("action"), str(request.get("arg", ""))
    if kind == "scene":
        from longarm.system import scenes      # it uses actions itself
        return scenes.play(arg)
    if kind == "play":
        return media.play(arg, request.get("n"))
    if kind in ("focus_window", "close_window", "minimize_window", "maximize_window", "move_window"):
        return windows.window(arg, kind.split("_")[0])
    if kind in WITH_ARGUMENT:
        result = WITH_ARGUMENT[kind](arg)
    elif kind in PLAIN:
        result = PLAIN[kind]()
    else:
        raise ValueError(t("I cannot do that"))
    return result if isinstance(result, str) else None
