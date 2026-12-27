"""Files the owner offers to the phone. Only what was added here can be downloaded."""
import json, os, secrets, time

from longarm.core.config import CONFIG_DIR

FILE = CONFIG_DIR + "/outbox.json"
KEPT = 30


def load():
    try:
        with open(FILE) as f:
            return [item for item in json.load(f) if os.path.isfile(item["path"])]
    except (OSError, ValueError, KeyError):
        return []


def add(paths):
    """Returns how many files were added."""
    added = [{"id": secrets.token_hex(8), "path": os.path.realpath(p), "when": time.time()}
             for p in paths if os.path.isfile(p)]
    if added:
        fresh = {item["path"] for item in added}
        items = added + [item for item in load() if item["path"] not in fresh]
        os.makedirs(CONFIG_DIR, mode=0o700, exist_ok=True)
        with os.fdopen(os.open(FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
            json.dump(items[:KEPT], f)
    return len(added)


def listing():
    return [{"id": i["id"], "name": os.path.basename(i["path"]), "size": os.path.getsize(i["path"])} for i in load()]


def path(ident):
    found = next((i["path"] for i in load() if i["id"] == ident), None)
    if not found:
        raise ValueError("no such file")
    return found
