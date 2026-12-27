"""Find a phone: the computer calls one of them, and if it is listening it starts to ring."""
import os, time

from longarm.core.config import CONFIG_DIR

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


def stop(member):
    touch(mark("stop", member))


def listening(member):
    return time.time() - changed(mark("listen", member)) < HOLD + 20


def wait(member, since):
    """Held until somebody calls or takes the call back; the answer names which and when."""
    deadline = time.time() + HOLD
    while True:
        touch(mark("listen", member))
        at, kind = max((changed(mark(kind, member)), kind) for kind in ("ring", "stop"))
        if at > since and time.time() - at < FRESH:
            return {kind: at}
        if time.time() > deadline:
            return {}
        time.sleep(1)
