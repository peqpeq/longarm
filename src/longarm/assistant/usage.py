"""Statistics of the assistant: tokens, requests and instant commands, per day."""
import datetime, json, os, threading

from longarm.core.config import CONFIG_DIR

FILE = CONFIG_DIR + "/usage.json"
LOCK = threading.Lock()


def load():
    try:
        with open(FILE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _count(**added):
    model = added.pop("model", "")
    with LOCK:
        days = load()
        day = days.setdefault(datetime.date.today().isoformat(), {})
        for key, value in added.items():
            day[key] = day.get(key, 0) + value
        if model:
            models = day.setdefault("models", {})
            models[model] = models.get(model, 0) + added.get("tokens", 0)
            counts = day.setdefault("model_requests", {})
            counts[model] = counts.get(model, 0) + 1
        os.makedirs(CONFIG_DIR, mode=0o700, exist_ok=True)
        with open(FILE, "w") as f:
            json.dump(days, f)


def record(tokens, cost=0.0, model=""):
    """One request answered by an agent."""
    _count(tokens=tokens, cost=cost, requests=1, model=model)


def record_quick():
    """One command done by the built-in rules, without any tokens."""
    _count(quick=1)


def record_claude(out, model):
    """Record the JSON output of the claude CLI and return the tokens of that call."""
    used = out.get("usage") or {}
    tokens = sum(used.get(key) or 0 for key in
                 ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"))
    if tokens:
        record(tokens, out.get("total_cost_usd") or 0.0, model)
    return tokens


def _total(picked):
    total = {key: sum(day.get(key, 0) for day in picked) for key in ("tokens", "cost", "requests", "quick")}
    total["cost"] = round(total["cost"], 4)
    return total


def average(model):
    """(tokens per request, requests) of a model, over the days that counted its requests."""
    tokens = requests = 0
    for day in load().values():
        count = day.get("model_requests", {}).get(model, 0)
        if count:
            requests += count
            tokens += day.get("models", {}).get(model, 0)
    return (round(tokens / requests) if requests else 0), requests


def summary():
    """Totals for today, this month and all time, and tokens by model."""
    days = load()
    today = datetime.date.today()
    models = {}
    for day in days.values():
        for name, tokens in day.get("models", {}).items():
            models[name] = models.get(name, 0) + tokens
    return {"today": _total([v for d, v in days.items() if d == today.isoformat()]),
            "month": _total([v for d, v in days.items() if d.startswith(today.isoformat()[:7])]),
            "total": _total(list(days.values())),
            "models": models}
