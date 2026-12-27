"""Shut the computer down later. The timer belongs to systemd, so a restart of the service does not lose it."""
import os, time

from longarm.core.config import CONFIG_DIR, require
from longarm.core.i18n import t
from longarm.core.shell import run

AT = CONFIG_DIR + "/off-at"      # when it will happen, for the phone to show
UNIT, WARNING = "longarm-off", "longarm-off-warn"
LONGEST = 12 * 60


def schedule(unit, seconds, *command):
    run("systemd-run", "--user", "--collect", "-q", f"--unit={unit}", f"--on-active={seconds}s",
        "--timer-property=AccuracySec=1s", *command)


def start(minutes):
    require("power")
    if not 1 <= minutes <= LONGEST:
        raise ValueError(t("from 1 minute to 12 hours"))
    cancel()
    at = time.time() + minutes * 60
    schedule(UNIT, minutes * 60, "systemctl", "poweroff")
    clock = time.strftime("%H:%M", time.localtime(at))
    run("notify-send", "--", "longarm", t("The computer will shut down at {}", clock))
    if minutes > 1:
        schedule(WARNING, (minutes - 1) * 60, "notify-send", "-u", "critical", "--", "longarm",
                 t("The computer shuts down in a minute"))
    os.makedirs(CONFIG_DIR, mode=0o700, exist_ok=True)
    with open(AT, "w") as f:
        f.write(str(at))
    return clock


def cancel():
    """True when there was a timer."""
    was = left() > 0
    for unit in (UNIT, WARNING):
        run("systemctl", "--user", "stop", unit + ".timer")
    if os.path.exists(AT):
        os.remove(AT)
    return was


def left():
    """Seconds until the computer shuts down, 0 without a timer."""
    try:
        with open(AT) as f:
            seconds = int(float(f.read()) - time.time())
    except (OSError, ValueError):
        return 0
    # the file outlives a reboot: the timer itself has the last word
    if seconds <= 0 or run("systemctl", "--user", "is-active", UNIT + ".timer") != "active":
        return 0
    return seconds
