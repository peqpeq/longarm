"""Commands for later, and shutting down later."""
import re, threading, time

from longarm.assistant.commands.basics import do, said
from longarm.core.config import me
from longarm.core.i18n import t
from longarm.system import offtimer


TIMERS = []


UNITS = {"с": 1, "сек": 1, "секунд": 1, "секунду": 1, "секунды": 1, "мин": 60, "минут": 60, "минуту": 60, "минуты": 60,
         "ч": 3600, "час": 3600, "часа": 3600, "часов": 3600, "sec": 1, "second": 1, "seconds": 1, "min": 60, "minute": 60,
         "minutes": 60, "hour": 3600, "hours": 3600, "sekundi": 1, "minuti": 60, "tunni": 3600}


def seconds(count, unit):
    return int(count or 1) * UNITS[unit]


def later(delay, job):
    """Held in memory: a restart of the service forgets it."""
    if not 0 < delay <= 24 * 3600:
        return False
    timer = threading.Timer(delay, job)
    timer.daemon = True
    TIMERS.append(timer)
    timer.start()


def delayed(count, unit, phrase):
    """Another instant command, later. Those that need a confirmation are not scheduled."""
    from longarm.assistant.commands.rules import RULES
    for pattern, handler in RULES:
        m = re.fullmatch(pattern, phrase)
        if m and handler not in (in_time, then_in):
            if getattr(handler, "confirms", False):
                return said(t("Sleep, reboot and shutdown are not done on a timer: they need your confirmation"))
            delay = seconds(count, unit)
            if later(delay, lambda: handler(m)) is False:
                return False
            return said(t("I will do it at {}", time.strftime("%H:%M", time.localtime(time.time() + delay))))
    return False


def in_time(m):
    return delayed(m[1], m[2], m[3])


def then_in(m):
    return delayed(m[2], m[3], m[1])


def cancel_timers(m):
    offtimer.cancel()
    for timer in TIMERS:
        timer.cancel()
    TIMERS.clear()
    return said(t("Timers are cancelled"))


def off_later(m):
    """The phone asks to confirm before the timer is set."""
    minutes = seconds(m[1], m[2]) // 60
    if not 1 <= minutes <= offtimer.LONGEST:
        return False
    return {"reply": t("Please confirm"), "confirm": [{"target": me(), "action": f"off-in:{minutes}"}]}


OFF = r"(?:выключи(?: комп| компьютер)?|выключение|shut ?down|power off|lulita arvuti valja|lülita arvuti välja)"


def shutdown_rules():
    """"shut down in 40 minutes" in either order."""
    number, unit = r"(\d+)? ?", r"(%s)" % "|".join(sorted(UNITS, key=len, reverse=True))
    return [(rf"{OFF} (?:через|in|after) {number}{unit}", off_later),
            (rf"(?:через|in|after) {number}{unit} {OFF}", off_later),
            (rf"{number}{unit} pärast {OFF}|{OFF} {number}{unit} pärast",
             lambda m: off_later([None, m[1] or m[3], m[2] or m[4]])),
            (r"(?:отмени|сбрось) выключение|cancel (?:the )?shutdown|tühista väljalülitamine", cancel_timers)]
