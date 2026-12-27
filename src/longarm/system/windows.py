"""Open windows (through a KWin script) and installed applications."""
from pathlib import Path
import glob, json, os, re, subprocess, sys, tempfile, threading, time

from longarm.paths import helper
from longarm.core.shell import run
from longarm.core.i18n import t

KWIN_LOCK = threading.Lock()
ICONS = {}

def kwin(js):
    with KWIN_LOCK:
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
            f.write(js)
        k = ("busctl", "--user", "call", "org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting")
        since = f"@{int(time.time())}"
        run(*k, "loadScript", "ss", f.name, "phone-remote")
        run(*k, "start")
        time.sleep(0.7)
        run(*k, "unloadScript", "s", "phone-remote")
        os.unlink(f.name)
        return run("journalctl", "--user", "--since", since, "--no-pager", "-o", "cat")

def windows():
    out = kwin('for (const w of workspace.windowList()) if (w.normalWindow || w.dialog) '
               'print("PHONEWIN\\t" + w.internalId + "\\t" + w.desktopFileName + "\\t" + w.resourceClass + "\\t" + w.caption);')
    found = {}
    for line in out.splitlines():
        if "PHONEWIN\t" in line:
            i, desk, app, title = (line.split("PHONEWIN\t", 1)[1].split("\t", 3) + ["", "", ""])[:4]
            found[i] = {"id": i, "app": app, "desktop": desk, "title": title}
    return list(found.values())

APPLICATIONS = ("~/.local/share/applications", "/usr/share/applications")

def entry_icon(path):
    m = re.search(r"^Icon=(.+)$", Path(path).read_text(errors="replace"), re.M)
    return m[1].strip() if m else ""

def matching_entry(app):
    """The launcher of a window whose file is named differently: by the window class it declares, then by its name."""
    plain = lambda text: re.sub(r"[\W_]", "", text.lower())
    by_name = None
    for d in APPLICATIONS:
        for path in sorted(glob.glob(os.path.expanduser(d) + "/*.desktop")):
            entry = open(path, errors="replace").read().split("\n[Desktop Action")[0]
            key = lambda name: next(iter(re.findall(rf"^{name}=(.*)$", entry, re.M)), "").strip()
            if key("StartupWMClass").lower() == app.lower():
                return path
            if not by_name and plain(key("Name")) == plain(app):
                by_name = path
    return by_name

def icon_name(desktop, app):
    for base in (desktop, app, app.lower()):
        for d in APPLICATIONS:
            path = f"{os.path.expanduser(d)}/{os.path.basename(base)}.desktop"
            if base and os.path.exists(path) and entry_icon(path):
                return entry_icon(path)
    found = matching_entry(app) if app else None
    return (found and entry_icon(found)) or app.lower() or "application-x-executable"

def windows_with_icons():
    found = windows()
    names = [icon_name(w["desktop"], w["app"]) for w in found]
    missing = sorted({n for n in names if n not in ICONS})
    if missing:
        r = subprocess.run([sys.executable, helper("icons"), *missing], capture_output=True, text=True, timeout=30)
        got = json.loads(r.stdout or "{}")
        ICONS.update({n: got.get(n, "") for n in missing})
    for w, n in zip(found, names):
        w["icon"] = ICONS.get(n, "")
    return found

def window(wid, op):
    ops = {"focus": "workspace.activeWindow = w", "close": "w.closeWindow()", "minimize": "w.minimized = true",
           "maximize": "w.setMaximize(true, true)", "move": "workspace.activeWindow = w; workspace.slotWindowToNextScreen()"}
    if wid == "active" and op in ops:      # whatever the user is looking at
        return kwin(f"const w = workspace.activeWindow; if (w) {{ {ops[op]}; }}")
    if not re.fullmatch(r"\{[0-9a-f-]{36}\}", wid) or op not in ops:
        raise ValueError(t("there is no such window"))
    do = ops[op]
    kwin(f'for (const w of workspace.windowList()) if (String(w.internalId) === "{wid}") {{ {do}; }}')

def apps():
    found = {}
    for d in ("/usr/share/applications", os.path.expanduser("~/.local/share/applications")):
        for f in glob.glob(d + "/*.desktop"):
            entry = open(f, errors="replace").read().split("\n[Desktop Action")[0]
            name = re.search(r"^Name=(.*)$", entry, re.M)
            if name and "NoDisplay=true" not in entry:
                found[os.path.basename(f)[:-8]] = name[1]
    return found
