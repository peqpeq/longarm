"""The computers of the network."""
from longarm.network import net, pairing
from longarm.server.router import get, post


@get("/network")
def computers(request, query):
    return {"version": net.version(), "computers": pairing.computers()}


@post("/sync")
def sync(request, body, query):
    """Computers tell each other who is in the network."""
    if request.member["kind"] != "computer":
        raise PermissionError("forbidden")
    net.merge(body.get("members") or {})
    return {"members": net.load()}
