"""The chat with the assistant and what it has spent."""
from longarm.assistant import chat, chats, limits, usage
from longarm.core.config import me, settings
from longarm.network import approval
from longarm.server.router import get, post


@get("/chats")
def listing(request, query):
    return {"chats": chats.listing()}


@get("/chat")
def messages(request, query):
    found = chats.get(query.get("id", ""))
    return {"messages": found["messages"] if found else []}


@get("/usage")
def spent(request, query):
    return usage.summary()


@get("/limits")
def left(request, query):
    agent = settings()["agent"]
    return {"agent": agent, "limits": limits.read(agent)}


@post("/new-chat")
def new(request, body, query):
    return {"chat": chats.new()["id"]}


@post("/close-chat")
def close(request, body, query):
    chats.close(str(body.get("chat", "")))
    return {}


@post("/approve")
def approve(request, body, query):
    """The fingerprint for one held request."""
    approval.confirm(request.member["id"], query.get("id", ""), body)
    return {}


@post("/ask")
def ask(request, body, query):
    member = request.member["id"]
    if body.get("approved"):
        held = approval.take(member, str(body["approved"]))
        if held["file"]:
            return chat.send(held)
        return chat.ask(held["text"], held["chosen"], held["chat"], member, True)
    return chat.ask(str(body.get("text", "")), str(body.get("host") or me()), str(body.get("chat", "")), member)
