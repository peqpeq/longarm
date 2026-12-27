"""Files and notifications between the phone and the computer."""
from longarm.network import security
from longarm.server.router import get, post
from longarm.server.uploads import save_upload
from longarm.sharing import finder, outbox
from longarm.system import notify


@get("/outbox", "files")
def offered(request, query):
    return {"files": outbox.listing()}


@get("/outbox-file", "files")
def download(request, query):
    request.send_file(outbox.path(query.get("id", "")))


@get("/find", "files")
def search(request, query):
    """Names in the whole home folder: only after a fingerprint."""
    security.FILES.check(query.get("g", ""))
    return {"files": finder.search(query.get("q", ""))}


@post("/upload", "files", raw=True)
def upload(request, body, query):
    length = int(request.headers.get("Content-Length") or 0)
    return {"saved": save_upload(request.rfile, query.get("name", "file"), length)}


@post("/files-access")
def allow_search(request, body, query):
    security.signed(request.member["id"], "files", body)
    return {"grant": security.FILES.new()}


@post("/found", "files")
def found(request, body, query):
    security.FILES.check(str(body.get("g", "")))
    path = finder.path(str(body.get("id", "")))
    if body.get("do") == "open":
        finder.show(path)
        return {}
    return {"file": finder.offer(path)}


@post("/notify", "notifications")
def notification(request, body, query):
    notify.show(body)
    return {}
