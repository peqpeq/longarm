"""How many tokens the assistant spends, per day."""
import json, os, threading, time

from .config import CONFIG_DIR

FILE = CONFIG_DIR + "/usage.json"
LOCK = threading.Lock()


def load():
    try:
        with open(FILE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def record(tokens, cost=0.0):
    with LOCK:
        days = load()
        day = days.setdefault(time.strftime("%Y-%m-%d"), {"tokens": 0, "cost": 0.0, "requests": 0})
        day["tokens"] += tokens
        day["cost"] += cost
        day["requests"] += 1
        os.makedirs(CONFIG_DIR, mode=0o700, exist_ok=True)
        with open(FILE, "w") as f:
            json.dump(days, f)


def record_claude(out):
    """Record the JSON output of the claude CLI and return the tokens of that call."""
    used = out.get("usage") or {}
    tokens = sum(used.get(key) or 0 for key in
                 ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"))
    if tokens:
        record(tokens, out.get("total_cost_usd") or 0.0)
    return tokens


def summary():
    """Totals for today, this month and all time."""
    days = load()
    today = time.strftime("%Y-%m-%d")

    def total(prefix):
        picked = [v for day, v in days.items() if day.startswith(prefix)]
        return {"tokens": sum(v["tokens"] for v in picked), "cost": round(sum(v["cost"] for v in picked), 4),
                "requests": sum(v["requests"] for v in picked)}

    return {"today": total(today), "month": total(today[:7]), "total": total("")}
