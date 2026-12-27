"""Find my phone: the computer asks, a phone that is listening starts to ring."""
import os, time

from .config import CONFIG_DIR

ASKED = CONFIG_DIR + "/ring"            # written by the desktop program, read by the service
HEARD = CONFIG_DIR + "/ring-listener"   # touched whenever a phone is waiting
HOLD = 50          # seconds one request of the phone is kept open
FRESH = 60         # an older call is not worth ringing for


def touch(path):
    os.makedirs(CONFIG_DIR, mode=0o700, exist_ok=True)
    with open(path, "w"):
        pass


def changed(path):
    try:
        return os.path.getmtime(path)
    except OSError:
        return 0


def call():
    touch(ASKED)


def listening():
    return time.time() - changed(HEARD) < HOLD + 20


def wait(since):
    """Held until somebody calls; the answer is the time of the call, or 0."""
    deadline = time.time() + HOLD
    while True:
        touch(HEARD)
        asked = changed(ASKED)
        if asked > since and time.time() - asked < FRESH:
            return {"ring": asked}
        if time.time() > deadline:
            return {"ring": 0}
        time.sleep(1)
