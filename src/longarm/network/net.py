"""The network: the computers and phones that belong together.

Every member has a secret of its own. The computers keep only its hash, in members.json, and copy that list
to each other, so a member added or removed on one computer is soon known to all of them.
"""
import contextlib, fcntl, hashlib, hmac, json, os, secrets, threading, time, urllib.request

from longarm.core.config import CONFIG_DIR, PORT, TOKEN_FILE, settings
from longarm.core.shell import run

FILE = CONFIG_DIR + "/members.json"
FIELDS = ("id", "name", "kind", "address", "mac", "hash", "updated", "removed")


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def load():
    try:
        with open(FILE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


@contextlib.contextmanager
def editing():
    """The service and the desktop app both change the list: one at a time."""
    os.makedirs(CONFIG_DIR, mode=0o700, exist_ok=True)
    with os.fdopen(os.open(FILE + ".lock", os.O_WRONLY | os.O_CREAT, 0o600), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        members = load()
        yield members
        with os.fdopen(os.open(FILE + ".new", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
            json.dump(members, f, indent=1, ensure_ascii=False)
        os.replace(FILE + ".new", FILE)


def save_token(token):
    os.makedirs(CONFIG_DIR, mode=0o700, exist_ok=True)
    with os.fdopen(os.open(TOKEN_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        f.write(token)


def token():
    """The secret of this computer, what it shows to the others."""
    try:
        with open(TOKEN_FILE) as f:
            found = f.read().strip()
    except OSError:
        found = ""
    if not found:
        found = secrets.token_urlsafe(32)
        save_token(found)
    return found


def address():
    found = run("tailscale", "ip", "-4").split()
    return found[0] if found and found[0].startswith("100.") else ""


def me():
    return settings()["id"]


def ensure_self(mac=None):
    """Keep this computer's own entry up to date. The first run starts a network of one."""
    if not os.path.exists(FILE):
        # an earlier version handed one shared secret to every phone: it stops working now
        save_token(secrets.token_urlsafe(32))
    values = settings()
    with editing() as members:
        old = members.get(values["id"], {})
        new = {"id": values["id"], "name": values["name"], "kind": "computer", "address": address() or old.get("address", ""),
               "mac": mac or old.get("mac", ""), "hash": digest(token()), "removed": False}
        if any(old.get(key) != value for key, value in new.items()):
            members[values["id"]] = {**new, "updated": time.time()}


def alive():
    return [m for m in load().values() if not m.get("removed")]


def computers():
    """The other computers of the network."""
    return [m for m in alive() if m["kind"] == "computer" and m["id"] != me() and m.get("address")]


def computer(ident):
    return next((c for c in computers() if c["id"] == ident), None)


def version():
    return max((m.get("updated", 0) for m in load().values()), default=0)


def identify(secret):
    """The member this secret belongs to, or None."""
    found = digest(secret)
    return next((m for m in alive() if hmac.compare_digest(m.get("hash", ""), found)), None)


def add(ident, name, kind, address_="", mac=""):
    """A new member; returns its id and the secret, which is not stored anywhere here."""
    secret = secrets.token_urlsafe(32)
    with editing() as members:
        # the same device connecting again replaces its old entry
        for m in members.values():
            if not m.get("removed") and m["kind"] == kind and m.get("address") == address_ and address_ and m["id"] != me():
                m.update(removed=True, updated=time.time())
        ident = ident if ident and kind == "computer" else f"{kind}-{secrets.token_hex(4)}"
        if ident in members and not members[ident].get("removed"):
            ident = f"{ident}-{secrets.token_hex(2)}"
        members[ident] = {"id": ident, "name": name[:60] or ident, "kind": kind, "address": address_, "mac": mac,
                          "hash": digest(secret), "updated": time.time(), "removed": False}
    return ident, secret


def remove(ident):
    with editing() as members:
        if ident in members and ident != me():
            members[ident].update(removed=True, updated=time.time())


def merge(received):
    """Take the newer version of every entry. What this computer says about itself is not overruled."""
    with editing() as members:
        for ident, entry in received.items():
            if ident != me() and isinstance(entry, dict) and all(key in entry for key in FIELDS) \
                    and entry["id"] == ident and entry["updated"] > members.get(ident, {}).get("updated", 0):
                members[ident] = {key: entry[key] for key in FIELDS}


def call(address_, path, body=None, raw=None, timeout=8):
    """A request to another computer; returns the raw answer. raw is an open file to send as it is."""
    headers = {"Authorization": f"Bearer {token()}"}
    data = None if body is None else json.dumps(body).encode()
    if raw:
        data, headers["Content-Length"] = raw, str(os.fstat(raw.fileno()).st_size)
    request = urllib.request.Request(f"http://{address_}:{PORT}{path}", data, headers)
    with urllib.request.urlopen(request, timeout=timeout) as answer:
        return answer.read()


def sync():
    """Exchange the list with every other computer that answers."""
    for other in computers():
        try:
            merge(json.loads(call(other["address"], "/sync", {"members": load()}, timeout=5))["members"])
        except (OSError, ValueError, KeyError):
            pass      # asleep or away: it catches up later


def sync_soon():
    threading.Thread(target=sync, daemon=True).start()


def join(address_, code, mac=""):
    """Become a member of the network of the computer that shows the code."""
    values = settings()
    request = urllib.request.Request(f"http://{address_}:{PORT}/pair", json.dumps(
        {"code": code, "kind": "computer", "id": values["id"], "name": values["name"], "mac": mac}).encode())
    with urllib.request.urlopen(request, timeout=10) as answer:
        reply = json.loads(answer.read())
    save_token(reply["token"])
    with editing() as members:
        for ident, entry in reply["members"].items():
            if ident == reply["id"] or entry.get("updated", 0) > members.get(ident, {}).get("updated", 0):
                members[ident] = entry
    return reply["id"]
