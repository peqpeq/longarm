"""Paths and user settings. Settings live in config.json and are re-read on every use."""
import json, os, shutil, socket
from .i18n import t

os.environ.setdefault("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
os.environ.setdefault("DBUS_SESSION_BUS_ADDRESS", f"unix:path={os.environ['XDG_RUNTIME_DIR']}/bus")

PORT = 8765
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_DIR = os.environ.get("LONGARM_CONFIG_DIR") or os.path.expanduser("~/.config/phone-remote")
SETTINGS_FILE = CONFIG_DIR + "/config.json"
TOKEN_FILE = CONFIG_DIR + "/token"
PHONE_KEY = CONFIG_DIR + "/phone.pub"
BLOCK = CONFIG_DIR + "/blocked"      # while this file exists the phone is shut out
CACHE_DIR = os.path.expanduser("~/.cache/phone-remote")
CLAUDE = shutil.which("claude") or os.path.expanduser("~/.local/bin/claude")

SINK = "@DEFAULT_AUDIO_SINK@"
SOURCE = "@DEFAULT_AUDIO_SOURCE@"

FEATURES = ("screen", "input", "clipboard", "files", "power", "chat", "notifications")
AGENTS = ("claude", "ollama", "command", "none")
DEFAULTS = {
    "id": socket.gethostname(),      # the phone signs requests for this id
    "name": socket.gethostname(),
    "computers": [],                 # the other computers: id, name, address, mac, token (empty = same token)
    "downloads": "~/Downloads/phone",
    "notify_text": True,             # show the message itself, not only who wrote
    "agent": "claude",               # who answers what the quick rules do not understand
    "chat_model": "sonnet",
    "language": "",                  # "" follows the system; "en", "ru", "et"
    "agent_command": "",             # for agent "command": reads the prompt on stdin, prints the answer
    "ollama_url": "http://127.0.0.1:11434",
    "allow": {feature: True for feature in FEATURES},
}


def settings():
    try:
        with open(SETTINGS_FILE) as f:
            saved = json.load(f)
    except (OSError, ValueError):
        saved = {}
    return {**DEFAULTS, **saved, "allow": {**DEFAULTS["allow"], **saved.get("allow", {})}}


def save(values):
    os.makedirs(CONFIG_DIR, mode=0o700, exist_ok=True)
    with os.fdopen(os.open(SETTINGS_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        json.dump(values, f, indent=2, ensure_ascii=False)


def me():
    return settings()["id"]


def computer(ident):
    """Settings of another computer, or None."""
    return next((c for c in settings()["computers"] if c.get("id") == ident), None)


def require(feature):
    if not settings()["allow"][feature]:
        raise PermissionError(t("this is switched off in the computer's settings"))
