"""Chat sessions: several conversations side by side, kept on this computer until closed."""
from longarm.core.i18n import t
import json, os, secrets, threading, time

from longarm.core.config import CONFIG_DIR

FILE = CONFIG_DIR + "/chats.json"
LOCK = threading.RLock()
KEPT_MESSAGES, KEPT_CHATS = 60, 20


def load():
    try:
        with open(FILE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def store(chats):
    os.makedirs(CONFIG_DIR, mode=0o700, exist_ok=True)
    with os.fdopen(os.open(FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        json.dump(chats[-KEPT_CHATS:], f, ensure_ascii=False)


def get(ident):
    return next((c for c in load() if c["id"] == ident), None)


def new():
    with LOCK:
        chat = {"id": secrets.token_hex(6), "title": "New chat", "updated": time.time(), "tokens": 0,
                "claude_id": None, "history": [], "messages": [], "note": ""}
        store(load() + [chat])
        return chat


def close(ident):
    with LOCK:
        store([c for c in load() if c["id"] != ident])


def add(ident, asked, answered, tokens=0, **state):
    """Append one exchange. A chat closed while the agent was thinking stays closed."""
    with LOCK:
        chats = load()
        chat = next((c for c in chats if c["id"] == ident), None)
        if not chat:
            return
        if not chat["messages"]:
            chat["title"] = asked.strip()[:28] or chat["title"]
        chat["messages"] = (chat["messages"] + [{"me": True, "text": asked},
                                                {"me": False, "text": answered, "tokens": tokens}])[-KEPT_MESSAGES:]
        chat["tokens"] += tokens
        chat["updated"] = time.time()
        chat.update(state)
        store(chats)


def listing():
    return [{**{key: c[key] for key in ("id", "tokens", "updated")}, "title": t(c["title"]) if c["title"] == "New chat" else c["title"]}
            for c in load()]
