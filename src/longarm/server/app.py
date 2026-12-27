"""HTTP interface. Listens on the Tailscale address only; every request carries the secret of a network member."""
import json, os, shutil, sys, threading, time, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from longarm.core import i18n
from longarm.core.config import BLOCK, PORT, require, settings
from longarm.core.i18n import t
from longarm.core.shell import run
from longarm.network import devices, net, pairing
from longarm.server import router
from longarm.server.routes import chat, control, files, network, screen      # noqa: F401  importing registers them
from longarm.system.waking import wake_info

LONGEST_BODY = {"/clip": 40 << 20}      # a picture; everything else is small
USUAL_BODY = 1 << 20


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

    def find(self, routes, path):
        """(function, raw) of the path, after checking that its feature is on; None for an unknown path."""
        found = routes.get(path)
        if not found:
            return None
        function, feature, raw = found
        if feature:
            require(feature)
        return function, raw

    def get(self, path, query):
        found = self.find(router.GET, path)
        if not found:
            return self.reply(404, {"error": "unknown"})
        answer = found[0](self, query)
        if answer is not None:
            self.reply(200, answer)

    def post(self, path, query):
        found = self.find(router.POST, path)
        function, raw = found or (None, False)
        body = None
        if not raw:
            length = int(self.headers.get("Content-Length") or 0)
            if length > LONGEST_BODY.get(path, USUAL_BODY):
                raise ValueError(t("the request is too long"))
            body = json.loads(self.rfile.read(length) or b"{}")
        if not function:
            return self.reply(404, {"error": "unknown"})
        answer = function(self, body, query)
        if answer is not None:
            self.reply(200, answer)


def keep_in_step():
    """This computer's entry stays current and the list is exchanged with the others."""
    while True:
        try:
            net.ensure_self((wake_info() or {}).get("mac"))
            net.sync()
        except Exception as e:
            print(f"network: {e}", file=sys.stderr)
        time.sleep(60)


def serve(address=""):
    """Listen on the Tailscale address (or the one given) until stopped."""
    i18n.set_default(settings()["language"])
    host = address or run("tailscale", "ip", "-4")
    if not host:
        sys.exit("no Tailscale address")
    net.ensure_self()
    threading.Thread(target=keep_in_step, daemon=True).start()
    ThreadingHTTPServer((host, PORT), Handler).serve_forever()
