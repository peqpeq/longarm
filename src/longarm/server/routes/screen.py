"""Watching and controlling the screen, and the keys that sign for it."""
from longarm.core.i18n import t
from longarm.network import security
from longarm.server.router import get, post
from longarm.system import pad, screen, stream


@get("/challenge")
def challenge(request, query):
    return security.challenge(request.member["id"])


@post("/enroll")
def enroll(request, body, query):
    security.enroll(request.member["id"], str(body.get("key", "")))
    return {}


@get("/screen", "screen")
def picture(request, query):
    security.VIEW.check(query.get("g", ""))
    request.send_bytes(screen.screen(int(query.get("m", "0"))), "image/jpeg")


@get("/video", "screen")
def video(request, query):
    security.VIEW.check(query.get("g", ""))
    stream.serve(request, int(query.get("m", "0")), int(query.get("q", "-1")), query["g"])


@post("/video-ctl")
def steer(request, body, query):
    if not stream.steer(body):
        request.reply(400, {"error": t("unknown input")})
        return None
    return {}


@post("/view", "screen")
def allow_view(request, body, query):
    security.signed(request.member["id"], "view", body)
    return {"grant": security.VIEW.new()}


@post("/control", "input")
def allow_control(request, body, query):
    security.signed(request.member["id"], "control", body)
    return {"grant": security.INPUT.new()}


@post("/control-end")
def end_control(request, body, query):
    security.INPUT.revoke(str(body.get("grant", "")))
    pad.stop()
    return {}
