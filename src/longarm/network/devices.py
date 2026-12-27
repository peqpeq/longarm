"""When each member of the network last asked this computer for something."""
import json, os, threading, time

from longarm.core.config import CONFIG_DIR

FILE = CONFIG_DIR + "/devices.json"
KEEP = 30 * 24 * 3600
_lock = threading.Lock()


def load():
    try:
        with open(FILE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def seen(member):
    with _lock:
        devices, now = load(), int(time.time())
        if now - devices.get(member, 0) < 10:      # the phone asks every few seconds
            return
        devices = {m: at for m, at in devices.items() if now - at < KEEP}
        devices[member] = now
        os.makedirs(CONFIG_DIR, mode=0o700, exist_ok=True)
        with open(FILE, "w") as f:
            json.dump(devices, f)
