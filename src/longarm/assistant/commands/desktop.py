"""Windows in front, desktops, keyboard layout, power modes, monitors and scenes."""
from longarm.assistant.commands.basics import said
from longarm.core.i18n import t
from longarm.core.shell import run
from longarm.system import discord, scenes
from longarm.system.windows import window


def play_scene(name):
    return lambda m: scenes.play(name)


def voice(what, arg=None):
    def run_it(m):
        try:
            return {"reply": getattr(discord, what)(*(() if arg is None else (m[arg] or "",)))}
        except (ValueError, OSError) as e:
            return {"reply": str(e)}
    return run_it


def active(op):
    return lambda m: window("active", op)


def shortcut(name):
    """A KDE shortcut pressed for the user."""
    return lambda m: run("busctl", "--user", "call", "org.kde.kglobalaccel", "/component/kwin",
                         "org.kde.kglobalaccel.Component", "invokeShortcut", "s", name) and None


def next_layout(m):
    run("busctl", "--user", "call", "org.kde.keyboard", "/Layouts", "org.kde.KeyboardLayouts", "switchToNextLayout")


def power_mode(profile):
    def run_it(m):
        run("powerprofilesctl", "set", profile)
    return run_it


def tell_power_mode(m):
    names = {"performance": t("performance"), "balanced": t("balanced"), "power-saver": t("power saving")}
    mode = run("powerprofilesctl", "get")
    return said(t("Power mode: {}", names.get(mode, mode)))


def only_monitor(which):
    return lambda m: scenes.monitors(which)
