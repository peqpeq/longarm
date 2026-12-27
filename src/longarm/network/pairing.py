"""Connecting a device: a computer shows a short code, the newcomer trades it for a secret of its own."""
import hmac, json, os, secrets, threading, time

from longarm.network import net
from longarm.core.config import CONFIG_DIR, PORT
from longarm.core.shell import run
from longarm.core.i18n import t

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


address = net.address


def computers():
    """The computers a phone can control, this one first."""
    everyone = sorted((m for m in net.alive() if m["kind"] == "computer" and m.get("address")),
                      key=lambda m: m["id"] != net.me())
    return [{"id": m["id"], "name": m["name"], "url": f"http://{m['address']}:{PORT}"} for m in everyone]


def redeem(request, source):
    """source is the Tailscale address the request came from."""
    code = str(request.get("code", ""))
    with LOCK:
        state = _read()
        if not state:
            raise PermissionError(t("pairing is not open on the computer: press “Add a phone”"))
        if not hmac.compare_digest(state["code"].encode(), code.encode()):
            state["tries"] += 1
            _write(state)
            raise PermissionError(t("wrong code"))
        stop()
    kind = "computer" if request.get("kind") == "computer" else "phone"
    net.ensure_self()
    ident, secret = net.add(str(request.get("id", ""))[:60], str(request.get("name", "")), kind, source,
                            str(request.get("mac", ""))[:20])
    net.sync_soon()
    run("notify-send", "--", "longarm", t("Device connected"))
    if kind == "computer":
        return {"id": ident, "token": secret, "members": net.load()}
    return {"id": ident, "token": secret, "version": net.version(),
            "computers": [{**c, "token": secret} for c in computers()]}
