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
KEYS_DIR = CONFIG_DIR + "/keys"      # public keys of the members, for signatures
BLOCK = CONFIG_DIR + "/blocked"      # while this file exists the phone is shut out
CACHE_DIR = os.path.expanduser("~/.cache/phone-remote")
CLAUDE = shutil.which("claude") or os.path.expanduser("~/.local/bin/claude")
CODEX = shutil.which("codex") or os.path.expanduser("~/.local/bin/codex")

SINK = "@DEFAULT_AUDIO_SINK@"
SOURCE = "@DEFAULT_AUDIO_SOURCE@"

FEATURES = ("screen", "input", "clipboard", "files", "power", "chat", "notifications")
AGENTS = ("claude", "codex", "ollama", "command", "none")
TOOL_AGENTS = ("claude", "codex")      # agents that have tools of their own
ACCESS = ("web", "read", "run", "danger")      # run: commands that change nothing; danger: any command
DEFAULTS = {
    "cheap": False,                  # try the local model first, the main agent only when it gives up
    "scenes": {},                    # changes to the scenes of remote/scenes.py
    "grants": {},                    # per agent, what the owner allowed it: {"codex": {"web": True}}
    "id": socket.gethostname(),      # the phone signs requests for this id
    "name": socket.gethostname(),
    "downloads": "~/Downloads/phone",
    "notify_text": True,             # show the message itself, not only who wrote
    "agent": "claude",               # who answers what the quick rules do not understand
    "models": {},                    # chosen model per agent
    "chat_model": "sonnet",          # the single choice of earlier versions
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


def access(agent):
    """What the owner allowed this agent; everything is off until switched on."""
    granted = settings()["grants"].get(agent, {})
    return {key: bool(granted.get(key)) for key in ACCESS}


def me():
    return settings()["id"]


def require(feature):
    if not settings()["allow"][feature]:
        raise PermissionError(t("this is switched off in the computer's settings"))
