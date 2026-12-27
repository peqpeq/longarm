"""How much of the subscription is left, as Claude Code and Codex themselves report it. Asking costs no tokens."""
import datetime, json, os, re, subprocess, threading, time

from .config import CACHE_DIR, CLAUDE, CODEX

MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
KEPT = 120      # seconds an answer is reused: asking starts a program
CACHE = {}
LOCK = threading.Lock()


def claude_reset(text):
    """"Jan 3, 2027, 2pm" or "Dec 28, 12:10am" as "03.01 14:00"."""
    m = re.match(r"(\w{3}) (\d+)(?:, \d{4})?, (\d+)(?::(\d+))?(am|pm)", text.strip(), re.I)
    if not m or m[1].lower() not in MONTHS:
        return text.strip()
    hour = int(m[3]) % 12 + (12 if m[5].lower() == "pm" else 0)
    return f"{int(m[2]):02}.{MONTHS.index(m[1].lower()) + 1:02} {hour:02}:{int(m[4] or 0):02}"


def claude():
    args = [CLAUDE, "-p", "/usage", "--output-format", "json", "--setting-sources", "", "--tools", "",
            "--strict-mcp-config"]
    r = subprocess.run(args, cwd=CACHE_DIR, capture_output=True, text=True, timeout=60)
    text = json.loads(r.stdout).get("result", "")
    rows = re.findall(r"^Current (session|week)[^:\n]*: (\d+)% used.*?resets ([^(\n]+)", text, re.M)
    return [{"window": "5h" if kind == "session" else "week", "left": max(0, 100 - int(used)),
             "resets": claude_reset(resets)} for kind, used, resets in rows]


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
                found = (answer.get("result") or {}).get("rateLimits") or {}
                break
    finally:
        giving_up.cancel()
        p.kill()
        p.wait()
    rows = []
    for window in (found.get("primary"), found.get("secondary")):
        if window:
            resets = datetime.datetime.fromtimestamp(window["resetsAt"]).strftime("%d.%m %H:%M") if window.get("resetsAt") else ""
            rows.append({"window": "week" if (window.get("windowDurationMins") or 0) > 1440 else "5h",
                         "left": max(0, round(100 - window.get("usedPercent", 0))), "resets": resets})
    return rows


SOURCES = {"claude": (claude, CLAUDE), "codex": (codex, CODEX)}


def read(agent):
    """[{window: "5h"|"week", left: percent, resets: "dd.mm hh:mm"}]; empty when the agent has no such limit."""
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
