"""Discord voice channels through the local RPC of the official client (no self-bot).

One time setup in a terminal:  longarm-server discord-setup
The keys of your own Discord application live in ~/.config/phone-remote/discord.json.
"""
import getpass, json, os, socket, struct, sys, time, urllib.parse, urllib.request, uuid
from longarm.core.i18n import t

CONFIG = os.path.expanduser("~/.config/phone-remote/discord.json")
SCOPES = ["rpc", "identify", "rpc.voice.read", "rpc.voice.write"]
REDIRECT = "http://localhost"


def load():
    try:
        with open(CONFIG) as f:
            return json.load(f)
    except FileNotFoundError:
        raise ValueError(t("Discord is not set up yet: run longarm-server discord-setup")) from None


def save(conf):
    fd = os.open(CONFIG, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(conf, f, ensure_ascii=False, indent=2)


def token(conf, **grant):
    data = urllib.parse.urlencode({"client_id": conf["client_id"], "client_secret": conf["client_secret"], **grant}).encode()
    request = urllib.request.Request("https://discord.com/api/oauth2/token", data,
                                     {"Content-Type": "application/x-www-form-urlencoded", "User-Agent": "phone-remote"})
    got = json.load(urllib.request.urlopen(request, timeout=15))
    conf.update(access=got["access_token"], refresh=got["refresh_token"], expires=time.time() + got["expires_in"])
    save(conf)


class Rpc:
    def __init__(self, client_id):
        self.s = socket.socket(socket.AF_UNIX)
        self.s.settimeout(15)
        try:
            self.s.connect(os.path.join(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"), "discord-ipc-0"))
        except OSError:
            raise ValueError(t("Discord is not running on the computer")) from None
        self.send(0, {"v": 1, "client_id": client_id})
        self.receive()

    def send(self, op, body):
        data = json.dumps(body).encode()
        self.s.sendall(struct.pack("<II", op, len(data)) + data)

    def read(self, n):
        data = b""
        while len(data) < n:
            part = self.s.recv(n - len(data))
            if not part:
                raise ValueError(t("Discord closed the connection"))
            data += part
        return data

    def receive(self):
        op, n = struct.unpack("<II", self.read(8))
        body = json.loads(self.read(n))
        if op == 2:
            raise ValueError("Discord: " + str(body.get("message")))
        return body

    def call(self, cmd, args=None, wait=15):
        nonce = str(uuid.uuid4())
        self.s.settimeout(wait)
        self.send(1, {"cmd": cmd, "args": args or {}, "nonce": nonce})
        while True:
            got = self.receive()
            if got.get("nonce") == nonce:
                if got.get("evt") == "ERROR":
                    raise ValueError("Discord: " + got["data"].get("message", t("error")))
                return got.get("data")


def connect():
    conf = load()
    if "refresh" not in conf:
        raise ValueError(t("Discord is not authorised yet: run longarm-server discord-setup"))
    if time.time() > conf["expires"] - 300:
        token(conf, grant_type="refresh_token", refresh_token=conf["refresh"])
    rpc = Rpc(conf["client_id"])
    rpc.call("AUTHENTICATE", {"access_token": conf["access"]})
    return rpc, conf


def norm(text):
    return "".join(c for c in text.lower().replace("ё", "е") if c.isalnum())


def channels(rpc):
    """Voice channels of every server as (id, channel, server)."""
    found = []
    for guild in rpc.call("GET_GUILDS")["guilds"]:
        for c in rpc.call("GET_CHANNELS", {"guild_id": guild["id"]})["channels"]:
            if c["type"] in (2, 13):
                found.append((c["id"], c["name"], guild["name"]))
    return found


def join(name=""):
    rpc, conf = connect()
    wanted = norm(name)
    every = channels(rpc)
    hits = [c for c in every if wanted and wanted in norm(c[1] + c[2])] or \
           [c for c in every if wanted and wanted in norm(c[2] + c[1])]
    if not hits and not wanted and conf.get("last"):
        hits = [c for c in every if c[0] == conf["last"]]
    if not hits:
        raise ValueError(t("Voice channels:") + " " + ", ".join(f"{c[1]} ({c[2]})" for c in every[:25]))
    cid, channel, guild = min(hits, key=lambda c: len(c[1]))
    rpc.call("SELECT_VOICE_CHANNEL", {"channel_id": cid, "force": True})
    conf["last"] = cid
    save(conf)
    return t("joined “{}” ({})", channel, guild)


def call(name):
    """Join the voice call of a direct chat. This alone does not ring the other side."""
    rpc, conf = connect()
    people = conf.get("people", {})
    hit = next((k for k in people if norm(name) and (norm(name) in norm(k) or norm(k) in norm(name))), None)
    if not hit:
        raise ValueError(t("I do not know who “{}” is. Add them: longarm-server discord-person NAME CHAT_ID", name))
    rpc.call("SELECT_VOICE_CHANNEL", {"channel_id": people[hit], "force": True})
    return t("opened the call with {}. Press “Call” in Discord: I cannot start ringing myself", hit)


def leave():
    rpc, _ = connect()
    rpc.call("SELECT_VOICE_CHANNEL", {"channel_id": None})
    return t("left the voice channel")


def mute(what="mic"):
    rpc, _ = connect()
    key = "deaf" if what == "deaf" else "mute"
    now = rpc.call("GET_VOICE_SETTINGS")[key]
    rpc.call("SET_VOICE_SETTINGS", {key: not now})
    return (t("switched off") if not now else t("switched on")) + " " + (t("the sound in Discord") if key == "deaf" else t("the microphone in Discord"))


def setup():
    print("1. https://discord.com/developers/applications → New Application (any name).")
    print(f"2. OAuth2: add {REDIRECT} to Redirects and save.")
    print("3. Copy the Client ID and Client Secret (Reset Secret) here. The secret is not shown while typing.\n")
    conf = {"client_id": input("Client ID: ").strip(), "client_secret": getpass.getpass("Client Secret: ").strip(), "people": {}}
    rpc = Rpc(conf["client_id"])
    print("Discord will now ask: press “Authorize”.")
    code = rpc.call("AUTHORIZE", {"client_id": conf["client_id"], "scopes": SCOPES}, wait=180)["code"]
    token(conf, grant_type="authorization_code", code=code, redirect_uri=REDIRECT)
    rpc.call("AUTHENTICATE", {"access_token": conf["access"]})
    print(f"Done. Voice channels seen: {len(channels(rpc))}")


def command(args):
    """The one time setup from a terminal: setup, or person NAME CHAT_ID."""
    command, rest = (args[0] if args else "setup"), args[1:]
    try:
        if command == "setup":
            setup()
        elif command == "person":
            conf = load()
            conf.setdefault("people", {})[rest[0]] = rest[1]
            save(conf)
            print("Added")
        else:
            print({"join": join, "call": call, "leave": leave, "mute": mute}[command](*rest))
    except (ValueError, OSError) as e:
        sys.exit(str(e))
