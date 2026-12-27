"""Live video: one viewer at a time, alive exactly as long as the connection."""
import json, os, re, select, socket, subprocess, sys, threading, time

from longarm.paths import helper
from longarm.core.config import BLOCK, require
from longarm.system.screen import clip_set
from longarm.network.security import INPUT, VIEW
from longarm.core.shell import run
from longarm.core.i18n import t

VIEWERS, LOCK = [], threading.Lock()
DENIED = [0.0]      # capture was refused: do not pop up new KDE dialogs for half a minute
QUALITY = ((960, 20, 900), (1280, 25, 2200), (1920, 30, 7000))      # width, fps, kbit/s
INPUT_COMMAND = re.compile(r"(click|right|down|drag|up|move) [\d.]+ [\d.]+|scroll [\d.]+ [\d.]+ -?\d+"
                           r"|key (enter|backspace|esc)|type [0-9a-f]{1,6}(\.[0-9a-f]{1,6}){0,199}")

def relayed(address):
    """True when the phone is reached through a Tailscale relay (narrow link)."""
    peers = json.loads(run("tailscale", "status", "--json") or "{}").get("Peer") or {}
    return any(address in p.get("TailscaleIPs", []) and not p.get("CurAddr") for p in peers.values())

def serve(handler, monitor, quality, token):
    """Run video.py and pipe its output into the HTTP response."""
    if quality not in (0, 1, 2):
        quality = 1 if relayed(handler.client_address[0]) else 2
    if time.time() - DENIED[0] < 30:
        return handler.reply(500, {"error": t("stream: did not start, the request was declined on the computer, retrying in half a minute")})
    width, fps, kbit = QUALITY[quality]
    with LOCK:
        for old in VIEWERS:
            old.terminate()
        process = subprocess.Popen([sys.executable, helper("video"), str(monitor), str(width), str(fps), str(kbit)],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        VIEWERS[:] = [process]

    def watch():        # the phone closed the connection (or got blocked): stop capturing at once
        try:
            while process.poll() is None and not os.path.exists(BLOCK):
                VIEW.extend(token)
                if select.select([handler.connection], [], [], 0.5)[0] and not handler.connection.recv(1024):
                    break
        except OSError:
            pass
        process.terminate()

    try:
        threading.Thread(target=watch, daemon=True).start()
        head = process.stdout.read(8)
        if len(head) < 8:
            if process.wait(timeout=5) == 1:
                DENIED[0] = time.time()
            return handler.reply(500, {"error": t("stream: did not start, allow screen capture on the computer")})
        handler.connection.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 1 << 16)    # keeps latency from piling up
        handler.send_response(200)
        handler.send_header("Content-Type", "application/octet-stream")
        handler.end_headers()
        handler.wfile.write(head)
        while chunk := process.stdout.read1(1 << 16):
            handler.wfile.write(chunk)
    except OSError:
        pass
    finally:
        process.terminate()
        try:
            process.wait(3)
        except subprocess.TimeoutExpired:
            process.kill()

def steer(body):
    """Switch monitor or sound of the running stream, or send mouse and keyboard input to it."""
    command = str(body.get("input", ""))
    if command or "text" in body:
        require("input")
        INPUT.check(str(body.get("grant", "")))
    if command and not INPUT_COMMAND.fullmatch(command):
        return False
    if "text" in body:
        clip_set(str(body["text"]))
        command = "key paste"
    with LOCK:
        for process in VIEWERS:
            if process.poll() is not None:
                continue
            lines = [f"{word} {int(body[word])}" for word in ("view", "sound") if word in body]
            for line in lines + ([command] if command else []):
                process.stdin.write(f"{line}\n".encode())
            process.stdin.flush()
    return True
