"""What the computer is doing and everything that changes it."""
import base64, os

from longarm.core import config
from longarm.network import security
from longarm.server.router import get, post
from longarm.system import offtimer, pad, ring, scenes
from longarm.system.actions import BUTTONS, act
from longarm.system.media import art
from longarm.system.power import unlock
from longarm.system.screen import clip_get, clip_set, clip_set_image, outputs
from longarm.system.status import status
from longarm.system.waking import wake
from longarm.system.windows import window, windows_with_icons


@get("/status")
def state(request, query):
    return status()


@get("/art")
def cover(request, query):
    request.send_bytes(art(), "image/*")


@get("/windows")
def open_windows(request, query):
    return {"windows": windows_with_icons(), "monitors": len(outputs())}


@get("/clip", "clipboard")
def clipboard(request, query):
    return clip_get()


@get("/ring")
def find_me(request, query):
    """A phone waits here to be found."""
    return ring.wait(request.member["id"], float(query.get("since", "0")))


# everything below changes the computer and answers with the fresh status
@post("/unlock")
def unlock_screen(request, body, query):
    security.signed(request.member["id"], "unlock", body)
    unlock()
    return status()


@post("/clip", "clipboard")
def set_clipboard(request, body, query):
    if "image" in body:
        clip_set_image(base64.b64decode(body["image"]))
    else:
        clip_set(str(body.get("text", "")))
    return status()


@post("/act")
def one_action(request, body, query):
    act(body)
    return status()


@post("/off-in", "power")
def shut_down_later(request, body, query):
    """0 takes the timer back."""
    minutes = int(body.get("minutes", 0))
    offtimer.start(minutes) if minutes else offtimer.cancel()
    return status()


@post("/scene")
def scene(request, body, query):
    scenes.play(str(body.get("name", "")))
    return status()


@post("/window")
def change_window(request, body, query):
    window(str(body.get("id", "")), str(body.get("op", "")))
    return status()


def press(button):
    def pressed(request, body, query):
        button()
        return status()
    return pressed


for path, button in BUTTONS.items():
    post(path)(press(button))


@post("/wake")
def wake_other(request, body, query):
    wake(str(body.get("host", "")))
    return {}


@post("/pad-stream", "input", raw=True)
def touchpad(request, body, query):
    """One connection, a command per line, under the same fingerprint as control of the screen."""
    grant = query.get("g", "")
    security.INPUT.check(grant)
    request.connection.settimeout(90)      # the phone sends an empty line every half a minute
    while line := request.rfile.readline(2000):
        if os.path.exists(config.BLOCK):
            break
        if command := line.decode(errors="replace").strip():
            security.INPUT.check(grant)
            pad.send(command)
    return {}
