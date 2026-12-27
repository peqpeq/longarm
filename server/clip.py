#!/usr/bin/env python3
"""Wayland clipboard over the data-control protocol, no third party packages.

clip.py get -> {"text": ...} or {"image": base64}; clip.py set text|image/png < data.
"""
import array, base64, json, os, select, socket, struct, sys

TEXT = ["text/plain;charset=utf-8", "UTF8_STRING", "text/plain", "TEXT", "STRING"]
IMAGES = ["image/png", "image/jpeg", "image/bmp", "image/webp"]

class Wayland:
    def __init__(self):
        path = os.environ.get("WAYLAND_DISPLAY", "wayland-0")
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.connect(path if path.startswith("/") else f"{os.environ['XDG_RUNTIME_DIR']}/{path}")
        self.buf, self.fds, self.last = b"", [], 1

    def new(self):
        self.last += 1
        return self.last

    def send(self, obj, opcode, payload=b"", fd=None):
        msg = struct.pack("=II", obj, (8 + len(payload)) << 16 | opcode) + payload
        extra = [(socket.SOL_SOCKET, socket.SCM_RIGHTS, array.array("i", [fd]))] if fd is not None else []
        self.sock.sendmsg([msg], extra)

    def read(self):
        """Next event as (object, opcode, payload)."""
        while len(self.buf) < 8 or len(self.buf) < struct.unpack_from("=I", self.buf, 4)[0] >> 16:
            data, anc, _, _ = self.sock.recvmsg(4096, socket.CMSG_SPACE(64))
            if not data: sys.exit("Wayland closed the connection")
            for level, kind, raw in anc:
                if level == socket.SOL_SOCKET and kind == socket.SCM_RIGHTS:
                    self.fds += array.array("i", raw[:len(raw) // 4 * 4])
            self.buf += data
        obj, head = struct.unpack_from("=II", self.buf)
        size = head >> 16
        payload, self.buf = self.buf[8:size], self.buf[size:]
        return obj, head & 0xFFFF, payload

def string(s):
    raw = s.encode() + b"\0"
    return struct.pack("=I", len(raw)) + raw + b"\0" * (-len(raw) % 4)

def unstring(p, at=0):
    n = struct.unpack_from("=I", p, at)[0]
    return p[at + 4:at + 3 + n].decode(), at + 4 + (n + 3) // 4 * 4

def connect():
    w = Wayland()
    registry, done = w.new(), w.new()
    w.send(1, 1, struct.pack("=I", registry))
    w.send(1, 0, struct.pack("=I", done))
    found = {}
    while True:
        obj, op, p = w.read()
        if obj == done: break
        if obj == registry and op == 0:
            iface, at = unstring(p, 4)
            found[iface] = struct.unpack_from("=I", p)[0]
    manager = next((i for i in ("ext_data_control_manager_v1", "zwlr_data_control_manager_v1") if i in found), None)
    if not manager or "wl_seat" not in found: sys.exit("the compositor gives no access to the clipboard")
    ids = []
    for iface in ("wl_seat", manager):
        ids.append(w.new())
        w.send(registry, 0, struct.pack("=I", found[iface]) + string(iface) + struct.pack("=II", 1, ids[-1]))
    seat, mgr = ids
    device = w.new()
    w.send(mgr, 1, struct.pack("=II", device, seat))
    return w, mgr, device

def get():
    w, _, device = connect()
    done = w.new()
    w.send(1, 0, struct.pack("=I", done))
    offers, chosen = {}, 0
    while True:
        obj, op, p = w.read()
        if obj == done: break
        if obj == device and op == 0: offers[struct.unpack("=I", p)[0]] = []
        elif obj == device and op == 1: chosen = struct.unpack("=I", p)[0]
        elif obj in offers and op == 0: offers[obj].append(unstring(p)[0])
    types = offers.get(chosen, [])
    mime = next((m for m in TEXT + IMAGES if m in types), None)
    if not mime: return {"text": ""}
    r, wr = os.pipe()
    w.send(chosen, 0, string(mime), wr)
    os.close(wr)
    data = b""
    while select.select([r], [], [], 5)[0]:
        chunk = os.read(r, 1 << 16)
        if not chunk or len(data) > 30 << 20: break
        data += chunk
    if mime in IMAGES: return {"image": base64.b64encode(data).decode()}
    return {"text": data.decode(errors="replace")}

def put(mime):
    data = sys.stdin.buffer.read()
    w, mgr, device = connect()
    source = w.new()
    w.send(mgr, 0, struct.pack("=I", source))
    for m in (TEXT if mime == "text" else [mime]):
        w.send(source, 0, string(m))
    w.send(device, 0, struct.pack("=I", source))
    done = w.new()
    w.send(1, 0, struct.pack("=I", done))
    while w.read()[0] != done: pass
    print("ok", flush=True)
    null = os.open(os.devnull, os.O_WRONLY)
    os.dup2(null, 1)
    while True:                      # serve the data until somebody else takes the clipboard
        obj, op, _ = w.read()
        if obj == source and op == 1: return
        if obj == source and op == 0:
            fd = w.fds.pop(0)
            try:
                view = memoryview(data)
                while view: view = view[os.write(fd, view):]
            except OSError:
                pass
            os.close(fd)

if __name__ == "__main__":
    if sys.argv[1:] == ["get"]: print(json.dumps(get()))
    else: put(sys.argv[2])
