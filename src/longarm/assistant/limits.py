"""How much of the subscription is left, as Claude Code and Codex themselves report it. Asking costs no tokens."""
import datetime, json, os, re, subprocess, threading, time

from longarm.core.config import CACHE_DIR, CLAUDE, CODEX
from longarm.core.i18n import t

MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
KEPT = 120      # seconds an answer is reused: asking starts a program
CACHE = {}
TOLD = set()
LOW = 20          # percent left that counts as running out
LENGTH = {"5h": 5 * 3600, "week": 7 * 86400}
LOCK = threading.Lock()


def claude_reset(text):
    """"Jan 3, 2027, 2pm" or "Dec 28, 12:10am" as a time; None if it reads differently."""
    m = re.match(r"(\w{3}) (\d+)(?:, (\d{4}))?, (\d+)(?::(\d+))?(am|pm)", text.strip(), re.I)
    if not m or m[1].lower() not in MONTHS:
        return None
    now = datetime.datetime.now()
    when = datetime.datetime(int(m[3] or now.year), MONTHS.index(m[1].lower()) + 1, int(m[2]),
                             int(m[4]) % 12 + (12 if m[6].lower() == "pm" else 0), int(m[5] or 0))
    if not m[3] and when < now - datetime.timedelta(days=1):      # January, said in December
        when = when.replace(year=now.year + 1)
    return when.timestamp()


def row(window, used, at, model=""):
    """model is empty for a limit that all models share."""
    when = datetime.datetime.fromtimestamp(at) if at else None
    shown = when.strftime("%H:%M" if when.date() == datetime.date.today() else "%d.%m %H:%M") if when else ""
    return {"window": window, "left": max(0, min(100, round(100 - used))), "resets": shown, "at": at or 0, "model": model}


def claude():
    args = [CLAUDE, "-p", "/usage", "--output-format", "json", "--setting-sources", "", "--tools", "",
            "--strict-mcp-config"]
    r = subprocess.run(args, cwd=CACHE_DIR, capture_output=True, text=True, timeout=60)
    text = json.loads(r.stdout).get("result", "")
    found = re.findall(r"^Current (session|week)(?: \(([^)]*)\))?: (\d+)% used.*?resets ([^(\n]+)", text, re.M)
    return [row("5h" if kind == "session" else "week", int(used), claude_reset(resets),
                "" if which in ("", "all models") else which.split()[0].lower())
            for kind, which, used, resets in found]


def codex():
    """The account's limits through the interface Codex offers to other programs."""
    ask = [{"id": 1, "method": "initialize", "params": {"clientInfo": {"name": "longarm", "version": "1"}}},
           {"method": "initialized"}, {"id": 2, "method": "account/rateLimits/read"}]
    p = subprocess.Popen([CODEX, "app-server"], cwd=CACHE_DIR, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, text=True)
    giving_up = threading.Timer(20, p.kill)
    giving_up.start()
    found = {}
    try:
        p.stdin.write("".join(json.dumps(line) + "\n" for line in ask))
        p.stdin.flush()
        for line in p.stdout:
            answer = json.loads(line)
            if answer.get("id") == 2:
                found = answer.get("result") or {}
                break
    finally:
        giving_up.cancel()
        p.kill()
        p.wait()
    shared = found.get("rateLimits") or {}
    others = [limit for key, limit in (found.get("rateLimitsByLimitId") or {}).items() if key != shared.get("limitId")]
    rows = []
    for limit in (shared, *others):
        model = "" if limit is shared else (limit.get("normalModelSlug") or limit.get("limitName") or "")
        for window in (limit.get("primary"), limit.get("secondary")):
            if window:
                rows.append(row("week" if (window.get("windowDurationMins") or 0) > 1440 else "5h",
                                window.get("usedPercent", 0), window.get("resetsAt"), model))
    return rows


SOURCES = {"claude": (claude, CLAUDE), "codex": (codex, CODEX)}


def read(agent):
    """[{window: "5h"|"week", left: percent, resets, at, model}]; empty when the agent has no such limit."""
    if agent not in SOURCES or not os.path.exists(SOURCES[agent][1]):
        return []
    with LOCK:
        when, rows = CACHE.get(agent, (0, []))
        if time.time() - when > KEPT:
            os.makedirs(CACHE_DIR, mode=0o700, exist_ok=True)
            try:
                rows = SOURCES[agent][0]()
            except (OSError, ValueError, KeyError, subprocess.SubprocessError):
                rows = []
            CACHE[agent] = time.time(), rows
        return rows


def of_model(rows, model):
    """The limits that apply to this model: the shared ones and its own."""
    return [r for r in rows if not r["model"] or r["model"] in model.lower()]


def trouble(row, now=None):
    """"low": little is left. "fast": at this pace it ends before it renews. Else empty."""
    if row["left"] < LOW:
        return "low"
    length = LENGTH[row["window"]]
    passed = 1 - (row["at"] - (now or time.time())) / length if row["at"] else 1
    used = 100 - row["left"]
    # early in a window a few percent look like a huge pace: wait until a good part is gone
    return "fast" if used >= 40 and 0 < passed < 1 and used / passed > 125 else ""


def warning(name, row):
    """The trouble in words, or empty."""
    kind = trouble(row)
    period = t("5 hours" if row["window"] == "5h" else "week")
    if kind == "low":
        return t("{} is running out ({}): {}% left, renews {}", name, period, row["left"], row["resets"])
    if kind == "fast":
        return t("{} is being used fast ({}): at this pace it ends before {}", name, period, row["resets"])
    return ""


def news(agent, name):
    """Warnings not yet given in their window. Uses what is known and asks again in the background."""
    rows = CACHE.get(agent, (0, []))[1]
    threading.Thread(target=read, args=(agent,), daemon=True).start()
    found = []
    for r in rows:
        key = (agent, r["window"], r["model"], trouble(r), r["at"])
        if trouble(r) and key not in TOLD:
            TOLD.add(key)
            found.append(warning(name, r))
    return found
