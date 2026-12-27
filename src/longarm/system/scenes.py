"""Scenes: several settings of the computer switched by one button. The owner adjusts them on the computer."""
import json, os

from longarm.system import audio, media, power
from longarm.system.actions import launch
from longarm.core.config import CONFIG_DIR, settings
from longarm.core.i18n import t
from longarm.core.shell import run
from longarm.system.windows import apps

NAMES = {"movie": "Cinema", "game": "Game", "night": "Sleeping"}
# monitors: keep, all, left, right, off; night_light: keep, on, off; volume and output: empty = leave as it is
BLANK = {"monitors": "keep", "night_light": "keep", "output": "", "volume": "", "app": "", "pause": False, "lock": False}
DEFAULTS = {"movie": {"monitors": "right", "night_light": "on"},
            "game": {"monitors": "all", "night_light": "off", "app": "steam"},
            "night": {"monitors": "off", "pause": True, "lock": True}}
LAYOUT = CONFIG_DIR + "/monitors.json"      # where the monitors stood before one was switched off


def scene(name):
    if name not in NAMES:
        raise ValueError(t("there is no such scene"))
    return {**BLANK, **DEFAULTS[name], **settings()["scenes"].get(name, {})}


def all_outputs():
    """Connected monitors, switched off ones included, left to right."""
    found = [o for o in json.loads(run("kscreen-doctor", "-j"))["outputs"] if o.get("connected", True)]
    try:
        with open(LAYOUT) as f:
            saved = json.load(f)
    except (OSError, ValueError):
        saved = {}
    if all(o.get("enabled") for o in found):      # the usual arrangement: remember it
        saved = {o["name"]: f"{o['pos']['x']},{o['pos']['y']}" for o in found}
        os.makedirs(CONFIG_DIR, mode=0o700, exist_ok=True)
        with open(LAYOUT, "w") as f:
            json.dump(saved, f)
    place = lambda o: int(saved.get(o["name"], f"{o['pos']['x']},0").split(",")[0])
    return sorted(found, key=place), saved


def monitors(wanted):
    if wanted == "keep":
        return
    if wanted == "off":
        return power.monitors("off")
    outputs, saved = all_outputs()
    keep = outputs if wanted == "all" or len(outputs) < 2 else [outputs[-1 if wanted == "right" else 0]]
    changes = [f"output.{o['name']}.enable" for o in keep]
    changes += [f"output.{o['name']}.position.{saved[o['name']]}" for o in keep if o["name"] in saved and len(keep) > 1]
    changes += [f"output.{o['name']}.disable" for o in outputs if o not in keep]
    run("kscreen-doctor", *changes)
    power.monitors("on")


def sound(output):
    """Select the audio output whose name the scene keeps."""
    for ident, name, selected in audio.sinks():
        if name == output:
            if not selected:
                run("wpctl", "set-default", ident)
            return
    raise ValueError(t("the audio output {} is not there", output))


def start(app):
    found = [key for key in apps() if app.lower() in key.lower()]
    if found:
        launch(min(found, key=len))


def night_light(wanted):
    if wanted != "keep" and power.night_on() != (wanted == "on"):
        power.night_light()


def play(name):
    """Do everything the scene says; what fails is reported, the rest is still done."""
    wanted = scene(name)
    # the lock screen wakes the monitors up: away() waits before switching them off
    leaving = wanted["lock"] and wanted["monitors"] == "off"
    steps = [(wanted["pause"] and media.media()["playing"], media.pause),
             (leaving, power.away),
             (wanted["lock"] and not leaving, power.lock),
             (not leaving, lambda: monitors(wanted["monitors"])),
             (True, lambda: night_light(wanted["night_light"])),
             (wanted["output"], lambda: sound(wanted["output"])),
             (str(wanted["volume"]), lambda: audio.volume(f"{int(wanted['volume'])}%")),
             (wanted["app"], lambda: start(wanted["app"]))]
    errors = []
    for needed, step in steps:
        if needed:
            try:
                step()
            except Exception as e:
                errors.append(str(e)[:80])
    if errors:
        raise ValueError("; ".join(errors))
