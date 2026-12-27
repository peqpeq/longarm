"""Connecting a phone: the desktop app shows a short code, the phone trades it for the settings."""
import hmac, json, os, secrets, threading, time

from .config import CONFIG_DIR, PHONE_KEY, PORT, TOKEN_FILE, settings
from .shell import run
from .i18n import t

FILE = CONFIG_DIR + "/pairing.json"
LOCK = threading.Lock()
LIFETIME, TRIES = 300, 5


def _write(state):
    os.makedirs(CONFIG_DIR, mode=0o700, exist_ok=True)
    with os.fdopen(os.open(FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        json.dump(state, f)


def _read():
    try:
        with open(FILE) as f:
            state = json.load(f)
    except (OSError, ValueError):
        return None
    return state if state["until"] > time.time() and state["tries"] < TRIES else None


def start():
    code = f"{secrets.randbelow(10 ** 6):06d}"
    _write({"code": code, "until": time.time() + LIFETIME, "tries": 0})
    return code


def waiting():
    return _read() is not None


def stop():
    if os.path.exists(FILE):
        os.unlink(FILE)


def address():
    found = run("tailscale", "ip", "-4").split()
    return found[0] if found else ""


def computers():
    """What the phone needs to know: this computer first, then the others."""
    values = settings()
    with open(TOKEN_FILE) as f:
        token = f.read().strip()
    listed = [{"id": values["id"], "name": values["name"], "url": f"http://{address()}:{PORT}", "token": token}]
    for c in values["computers"]:
        if c.get("id") and c.get("address") and c["id"] != values["id"]:
            listed.append({"id": c["id"], "name": c.get("name") or c["id"], "url": f"http://{c['address']}:{PORT}",
                           "token": c.get("token") or token})
    return listed


def redeem(code):
    with LOCK:
        state = _read()
        if not state:
            raise PermissionError(t("pairing is not open on the computer: press “Add a phone”"))
        if not hmac.compare_digest(state["code"].encode(), code.encode()):
            state["tries"] += 1
            _write(state)
            raise PermissionError(t("wrong code"))
        stop()
        # a newly connected phone has its own fingerprint key: forget the previous one
        if os.path.exists(PHONE_KEY):
            os.unlink(PHONE_KEY)
    run("notify-send", "--", "longarm", t("Phone connected"))
    return {"computers": computers()}
