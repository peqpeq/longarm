"""HTTP interface. Listens on the Tailscale address only; every request carries the secret of a network member."""
import base64, json, os, shutil, sys, threading, time, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import approval, chat, chats, devices, finder, i18n, limits, net, notify, offtimer, outbox, pad, pairing, ring, scenes, screen, security, stream, usage
from .actions import BUTTONS, act
from .config import BLOCK, PORT, me, require, settings
from .i18n import t
from .media import art
from .network import wake, wake_info
from .power import unlock
from .shell import run
from .status import status
from .windows import window, windows_with_icons

def save_upload(stream_in, name, length):
    folder = os.path.expanduser(settings()["downloads"])
    os.makedirs(folder, exist_ok=True)
    name = os.path.basename(name).lstrip(".")[:120] or "file"
    stem, ext = os.path.splitext(name)
    path, n = os.path.join(folder, name), 1
    while os.path.exists(path):
        path, n = os.path.join(folder, f"{stem}-{n}{ext}"), n + 1
    with open(path, "xb") as f:
        while length > 0:
            chunk = stream_in.read(min(length, 1 << 20))
            if not chunk:
                os.unlink(path)
                raise ValueError(t("the transfer was cut off"))
            f.write(chunk)
            length -= len(chunk)
    run("notify-send", "--", t("File from the phone"), path)
    return path


class Handler(BaseHTTPRequestHandler):
    timeout = 10
    member = None

    def reply(self, code, body):
        self.send_bytes(json.dumps(body).encode(), "application/json", code)

    def send_bytes(self, data, kind, code=200):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_file(self, path):
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(os.path.getsize(path)))
        self.end_headers()
        with open(path, "rb") as f:
            shutil.copyfileobj(f, self.wfile, 1 << 20)

    def do_GET(self):
        self.handle_safely(self.get)

    def do_POST(self):
        self.handle_safely(self.post)

    def handle_safely(self, method):
        i18n.use(self.headers.get("X-Language", ""))
        if self.command == "POST" and self.path == "/pair":       # the only request without a token
            return self.pair()
        header = self.headers.get("Authorization", "")
        self.member = net.identify(header[7:]) if header.startswith("Bearer ") else None
        if not self.member:
            return self.reply(403, {"error": t("this device is not in the network: connect it again")})
        devices.seen(self.member["id"])
        if os.path.exists(BLOCK):
            return self.reply(423, {"error": t("access is closed on this computer")})
        try:
            url = urllib.parse.urlsplit(self.path)
            method(url.path, {k: v[0] for k, v in urllib.parse.parse_qs(url.query).items()})
        except PermissionError as e:
            self.reply(403, {"error": str(e)[:200]})
        except Exception as e:
            self.reply(500, {"error": str(e)[:200]})

    def pair(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 < length <= 2000:
                raise ValueError(t("unknown request"))
            self.reply(200, pairing.redeem(json.loads(self.rfile.read(length)), self.client_address[0]))
        except PermissionError as e:
            self.reply(403, {"error": str(e)})
        except Exception as e:
            self.reply(500, {"error": str(e)[:200]})

    def follow_pad(self, grant):
        """The touchpad: one connection, a command per line, under the same fingerprint as control of the screen."""
        security.INPUT.check(grant)
        self.connection.settimeout(90)      # the phone sends an empty line every half a minute
        while line := self.rfile.readline(2000):
            if os.path.exists(BLOCK):
                break
            if command := line.decode(errors="replace").strip():
                security.INPUT.check(grant)
                pad.send(command)
        self.reply(200, {})

    def check_allowed(self, path):
        """Features the owner switched off on this computer."""
        feature = {"/screen": "screen", "/video": "screen", "/view": "screen", "/control": "input",
                   "/pad-stream": "input",
                   "/off-in": "power",
                   "/clip": "clipboard", "/upload": "files", "/outbox": "files", "/outbox-file": "files", "/find": "files",
                   "/found": "files", "/notify": "notifications"}.get(path)
        if feature:
            require(feature)

    def get(self, path, query):
        self.check_allowed(path)
        if path == "/status":
            self.reply(200, status())
        elif path == "/screen":
            security.VIEW.check(query.get("g", ""))
            self.send_bytes(screen.screen(int(query.get("m", "0"))), "image/jpeg")
        elif path == "/video":
            security.VIEW.check(query.get("g", ""))
            stream.serve(self, int(query.get("m", "0")), int(query.get("q", "-1")), query["g"])
        elif path == "/network":
            self.reply(200, {"version": net.version(), "computers": pairing.computers()})
        elif path == "/limits":
            agent = settings()["agent"]
            self.reply(200, {"agent": agent, "limits": limits.read(agent)})
        elif path == "/outbox":
            self.reply(200, {"files": outbox.listing()})
        elif path == "/find":      # names in the whole home folder: only after a fingerprint
            security.FILES.check(query.get("g", ""))
            self.reply(200, {"files": finder.search(query.get("q", ""))})
        elif path == "/ring":      # a phone waits here to be found
            self.reply(200, ring.wait(self.member["id"], float(query.get("since", "0"))))
        elif path == "/outbox-file":
            self.send_file(outbox.path(query.get("id", "")))
        elif path == "/usage":
            self.reply(200, usage.summary())
        elif path == "/chats":
            self.reply(200, {"chats": chats.listing()})
        elif path == "/chat":
            found = chats.get(query.get("id", ""))
            self.reply(200, {"messages": found["messages"] if found else []})
        elif path == "/challenge":
            self.reply(200, security.challenge(self.member["id"]))
        elif path == "/art":
            self.send_bytes(art(), "image/*")
        elif path == "/windows":
            self.reply(200, {"windows": windows_with_icons(), "monitors": len(screen.outputs())})
        elif path == "/clip":
            self.reply(200, screen.clip_get())
        else:
            self.reply(404, {"error": "unknown"})

    def post(self, path, query):
        self.check_allowed(path)
        if path == "/pad-stream":
            return self.follow_pad(query.get("g", ""))
        length = int(self.headers.get("Content-Length") or 0)
        if path == "/upload":
            if not 0 <= length <= 4 << 30:
                raise ValueError(t("the file is too large"))
            return self.reply(200, {"saved": save_upload(self.rfile, query.get("name", "file"), length)})
        if length > (40 << 20 if path == "/clip" else 1 << 20):
            raise ValueError(t("the request is too long"))
        body = json.loads(self.rfile.read(length) or b"{}")

        if path == "/sync":      # computers tell each other who is in the network
            if self.member["kind"] != "computer":
                raise PermissionError("forbidden")
            net.merge(body.get("members") or {})
            return self.reply(200, {"members": net.load()})
        if path == "/video-ctl":
            if not stream.steer(body):
                return self.reply(400, {"error": t("unknown input")})
            return self.reply(200, {})
        if path == "/enroll":
            security.enroll(self.member["id"], str(body.get("key", "")))
            return self.reply(200, {})
        if path == "/view":
            security.signed(self.member["id"], "view", body)
            return self.reply(200, {"grant": security.VIEW.new()})
        if path == "/control":
            security.signed(self.member["id"], "control", body)
            return self.reply(200, {"grant": security.INPUT.new()})
        if path == "/files-access":
            security.signed(self.member["id"], "files", body)
            return self.reply(200, {"grant": security.FILES.new()})
        if path == "/found":
            security.FILES.check(str(body.get("g", "")))
            found = finder.path(str(body.get("id", "")))
            if body.get("do") == "open":
                finder.show(found)
                return self.reply(200, {})
            return self.reply(200, {"file": finder.offer(found)})
        if path == "/control-end":
            security.INPUT.revoke(str(body.get("grant", "")))
            pad.stop()
            return self.reply(200, {})
        if path == "/wake":
            wake(str(body.get("host", "")))
            return self.reply(200, {})
        if path == "/new-chat":
            return self.reply(200, {"chat": chats.new()["id"]})
        if path == "/close-chat":
            chats.close(str(body.get("chat", "")))
            return self.reply(200, {})
        if path == "/notify":
            notify.show(body)
            return self.reply(200, {})
        if path == "/approve":      # the fingerprint for one held request
            approval.confirm(self.member["id"], query.get("id", ""), body)
            return self.reply(200, {})
        if path == "/ask":
            if body.get("approved"):
                held = approval.take(self.member["id"], str(body["approved"]))
                if held["file"]:
                    return self.reply(200, chat.send(held))
                return self.reply(200, chat.ask(held["text"], held["chosen"], held["chat"], self.member["id"], True))
            return self.reply(200, chat.ask(str(body.get("text", "")), str(body.get("host") or me()),
                                        str(body.get("chat", "")), self.member["id"]))

        # everything below changes the computer and answers with the fresh status
        if path == "/unlock":
            security.signed(self.member["id"], "unlock", body)
            unlock()
        elif path == "/clip":
            if "image" in body:
                screen.clip_set_image(base64.b64decode(body["image"]))
            else:
                screen.clip_set(str(body.get("text", "")))
        elif path == "/act":
            act(body)
        elif path == "/off-in":      # 0 takes the timer back
            minutes = int(body.get("minutes", 0))
            offtimer.start(minutes) if minutes else offtimer.cancel()
        elif path == "/scene":
            scenes.play(str(body.get("name", "")))
        elif path == "/window":
            window(str(body.get("id", "")), str(body.get("op", "")))
        elif path in BUTTONS:
            BUTTONS[path]()
        else:
            return self.reply(404, {"error": "unknown"})
        self.reply(200, status())


def keep_in_step():
    """This computer's entry stays current and the list is exchanged with the others."""
    while True:
        try:
            net.ensure_self((wake_info() or {}).get("mac"))
            net.sync()
        except Exception as e:
            print(f"network: {e}", file=sys.stderr)
        time.sleep(60)


def main():
    i18n.set_default(settings()["language"])
    host = sys.argv[1] if len(sys.argv) > 1 else run("tailscale", "ip", "-4")
    if not host:
        sys.exit("no Tailscale address")
    net.ensure_self()
    threading.Thread(target=keep_in_step, daemon=True).start()
    ThreadingHTTPServer((host, PORT), Handler).serve_forever()
