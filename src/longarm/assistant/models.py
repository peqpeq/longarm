"""The models each assistant can use, what they are good for and which one to take."""
import json, os, urllib.request

from longarm.core.config import settings

CODEX_CACHE = os.path.expanduser("~/.codex/models_cache.json")      # what Codex says the account has
# family: (what it is good for, typical tokens of one request here)
CLAUDE = {"haiku": ("Fastest and cheapest: enough for simple commands", 2000),
          "sonnet": ("Balanced: understands loosely worded requests and answers questions well", 1800),
          "opus": ("The smartest and the most expensive: for hard questions", 1800)}
CODEX = {"luna": ("Fast and light on your limit: enough for commands and everyday questions", 5200),
         "sol": ("Smarter: for vague requests and harder questions", 5200),
         "astra": ("The strongest, uses up the limit fastest", 5300)}
RECOMMENDED = {"claude": "sonnet", "codex": "luna", "ollama": "qwen3.5:4b"}      # family, for Ollama the model
# offered for download, smallest first; both fit an 8 GB video card
OLLAMA_OFFERED = ("qwen3.5:4b", "qwen3.5:9b")


def codex_models():
    """The newest model of each family the account offers, as (family, id)."""
    try:
        with open(CODEX_CACHE) as f:
            listed = sorted((m for m in json.load(f)["models"] if m.get("visibility") == "list"), key=lambda m: m["priority"])
    except (OSError, ValueError, KeyError):
        return []
    found = []
    for family in CODEX:
        newest = next((m["slug"] for m in listed if m["slug"].endswith("-" + family)), None)
        if newest:
            found.append((family, newest))
    return found


def ollama_installed():
    """{name: size in bytes} of the downloaded models."""
    try:
        url = settings()["ollama_url"].rstrip("/") + "/api/tags"
        return {m["name"]: m.get("size", 0) for m in json.load(urllib.request.urlopen(url, timeout=1))["models"]}
    except (OSError, ValueError, KeyError):
        return {}


def ollama_models():
    return list(ollama_installed())


def title(ident):
    if ident.startswith("gpt-"):
        version, _, family = ident[4:].rpartition("-")
        return f"GPT-{version} {family.title()}"
    return f"Claude {ident.title()}" if ident in CLAUDE else ident


def catalog(agent):
    """[{id, title, about, typical, recommended}] for the agent; empty if it has no choice of models."""
    if agent == "claude":
        rows = [(name, name) for name in CLAUDE]
    elif agent == "codex":
        rows = codex_models()
    elif agent == "ollama":
        sizes = ollama_installed()
        rows = [(name, name) for name in sizes]
    else:
        return []
    known = {"claude": CLAUDE, "codex": CODEX}.get(agent, {})
    return [{"id": ident, "title": title(ident), "about": known.get(family, ("", 0))[0],
             "typical": known.get(family, ("", 0))[1], "recommended": family == RECOMMENDED.get(agent),
             "size": sizes.get(ident, 0) if agent == "ollama" else 0}
            for family, ident in rows]


def chosen(agent):
    """The owner's model for this agent, else the recommended one. Empty lets the agent use its own default."""
    values = settings()
    picked = values["models"].get(agent)
    rows = catalog(agent)
    ids = [row["id"] for row in rows]
    if picked in ids or (picked and not ids):
        return picked
    if values["chat_model"] in ids:      # chosen before every agent had its own
        return values["chat_model"]
    return next((row["id"] for row in rows if row["recommended"]), ids[0] if ids else "")
