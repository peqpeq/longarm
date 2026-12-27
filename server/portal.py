"""KDE RemoteDesktop + ScreenCast portal session: screen capture and input injection.

KDE asks for permission the first time and remembers it through a single use restore token.
"""
import fcntl, os, signal, sys

from gi.repository import Gio, GLib

TOKEN_FILE = os.path.expanduser("~/.config/phone-remote/remote")
# KDE binds the token to the application. A manual run from another app must not spoil the service token.
if "/app-" in open("/proc/self/cgroup").read():
    TOKEN_FILE += ".manual"

PORTAL = ("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop")
SCREENCAST = (*PORTAL, "org.freedesktop.portal.ScreenCast")
REMOTE = (*PORTAL, "org.freedesktop.portal.RemoteDesktop")
BUTTONS = {"left": 272, "right": 273}
KEYS = {"enter": [28], "backspace": [14], "esc": [1], "paste": [29, 47], "tab": [15], "space": [57],
        "arrowup": [103], "arrowdown": [108], "arrowleft": [105], "arrowright": [106]}


class DesktopSession:
    def __init__(self):
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        self.sender = self.bus.get_unique_name()[1:].replace(".", "_")
        self.requests = 0
        self.handle, self.streams = self._open_guarded()

    def _request(self, interface, method, signature, args, options):
        """Call the portal and wait for its Response signal."""
        self.requests += 1
        token = f"phone{os.getpid()}_{self.requests}"
        options["handle_token"] = GLib.Variant("s", token)
        loop, answers = GLib.MainLoop(), []

        def answer(*signal_args):
            answers.append(signal_args[5].unpack())
            loop.quit()

        subscription = self.bus.signal_subscribe(
            PORTAL[0], "org.freedesktop.portal.Request", "Response",
            f"/org/freedesktop/portal/desktop/request/{self.sender}/{token}", None, Gio.DBusSignalFlags.NONE, answer)
        self.bus.call_sync(*interface, method, GLib.Variant(signature, (*args, options)), None,
                           Gio.DBusCallFlags.NONE, -1, None)
        GLib.timeout_add_seconds(90, loop.quit)
        loop.run()
        self.bus.signal_unsubscribe(subscription)
        if not answers or answers[0][0] != 0:
            sys.exit("screen capture was not allowed")
        return answers[0][1]

    def _open_guarded(self):
        """The token is single use: dying halfway through means KDE asks again.

        So SIGTERM waits until the new token is saved, and two copies cannot take the same one.
        """
        asked_to_quit = []
        with os.fdopen(os.open(TOKEN_FILE + ".lock", os.O_WRONLY | os.O_CREAT, 0o600), "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)       # nothing is taken while queued, so quitting here is safe
            signal.signal(signal.SIGTERM, lambda *_: asked_to_quit.append(True))
            result = self._open()
        if asked_to_quit:
            os._exit(0)
        return result

    def _open(self):
        handle = self._request(REMOTE, "CreateSession", "(a{sv})", [],
                               {"session_handle_token": GLib.Variant("s", f"s{os.getpid()}")})["session_handle"]
        devices = {"types": GLib.Variant("u", 3), "persist_mode": GLib.Variant("u", 2)}
        if os.path.exists(TOKEN_FILE):
            devices["restore_token"] = GLib.Variant("s", open(TOKEN_FILE).read().strip())
        self._request(REMOTE, "SelectDevices", "(oa{sv})", [handle], devices)
        self._request(SCREENCAST, "SelectSources", "(oa{sv})", [handle],
                      {"types": GLib.Variant("u", 1), "multiple": GLib.Variant("b", True),
                       "cursor_mode": GLib.Variant("u", 2)})
        result = self._request(REMOTE, "Start", "(osa{sv})", [handle, ""], {})
        if token := result.get("restore_token"):
            with os.fdopen(os.open(TOKEN_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
                f.write(token)
        return handle, sorted(result["streams"], key=lambda s: s[1].get("position", (0, 0)))

    def pipewire_fd(self):
        """Every stream needs its own connection: two sources on a shared one hang."""
        reply, fds = self.bus.call_with_unix_fd_list_sync(
            *SCREENCAST, "OpenPipeWireRemote", GLib.Variant("(oa{sv})", (self.handle, {})),
            None, Gio.DBusCallFlags.NONE, -1, None, None)
        return fds.get(reply.unpack()[0])

    def _notify(self, method, signature, *args):
        self.bus.call_sync(*REMOTE, method, GLib.Variant(signature, (self.handle, {}, *args)), None,
                           Gio.DBusCallFlags.NONE, 2000, None)

    def move(self, node, x, y):
        self._notify("NotifyPointerMotionAbsolute", "(oa{sv}udd)", node, x, y)

    def glide(self, dx, dy):
        """Move the pointer from where it is."""
        self._notify("NotifyPointerMotion", "(oa{sv}dd)", dx, dy)

    def button(self, name, pressed):
        self._notify("NotifyPointerButton", "(oa{sv}iu)", BUTTONS[name], int(pressed))

    def scroll(self, amount):
        # the portal scrolls up for positive values, the phone sends the opposite
        self._notify("NotifyPointerAxis", "(oa{sv}dd)", 0.0, float(-max(-900, min(900, amount))))

    def press(self, key):
        codes = KEYS[key]
        for code, state in [(c, 1) for c in codes] + [(c, 0) for c in reversed(codes)]:
            self._notify("NotifyKeyboardKeycode", "(oa{sv}iu)", code, state)

    def type_text(self, text):
        for char in text:
            n = ord(char)
            keysym = n if 0x20 <= n <= 0x7e else 0x01000000 + n
            self._notify("NotifyKeyboardKeysym", "(oa{sv}iu)", keysym, 1)
            self._notify("NotifyKeyboardKeysym", "(oa{sv}iu)", keysym, 0)
