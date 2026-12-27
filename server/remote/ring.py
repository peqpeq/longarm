"""Find a phone: the computer calls one of them, and if it is listening it starts to ring."""
import os, time

from .config import CONFIG_DIR

HOLD = 50          # seconds one request of the phone is kept open
FRESH = 60         # an older call is not worth ringing for


def mark(kind, member):
    """The file of a call ("ring", written by the desktop program) or of a waiting phone ("listen")."""
    return f"{CONFIG_DIR}/{kind}-{os.path.basename(member)}"


def touch(path):
    os.makedirs(CONFIG_DIR, mode=0o700, exist_ok=True)
    with open(path, "w"):
        pass


def changed(path):
    try:
        return os.path.getmtime(path)
    except OSError:
        return 0


def call(member):
    touch(mark("ring", member))


def listening(member):
    return time.time() - changed(mark("listen", member)) < HOLD + 20


def wait(member, since):
    """Held until somebody calls; the answer is the time of the call, or 0."""
    deadline = time.time() + HOLD
    while True:
        touch(mark("listen", member))
        asked = changed(mark("ring", member))
        if asked > since and time.time() - asked < FRESH:
            return {"ring": asked}
        if time.time() > deadline:
            return {"ring": 0}
        time.sleep(1)
