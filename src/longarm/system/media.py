"""Players: mpv, MPRIS, YouTube and Spotify."""
import json, os, re, socket, subprocess, time, urllib.parse, urllib.request

from longarm.assistant import usage
from longarm.core.config import CACHE_DIR, CLAUDE, settings
from longarm.core.shell import run, spawn
from longarm.core.i18n import t

PLAYER = ("/org/mpris/MediaPlayer2", "org.mpris.MediaPlayer2.Player")
SPOTIFY = "org.mpris.MediaPlayer2.spotify"

def players():
    out = run("busctl", "--user", "list", "--no-legend")
    return [l.split()[0] for l in out.splitlines() if l.startswith("org.mpris.MediaPlayer2.")]

def playing(p):
    return "Playing" in run("busctl", "--user", "get-property", p, *PLAYER, "PlaybackStatus")

def pause():
    """Pause whatever is playing, otherwise resume the first player."""
    ps = players()
    active = [p for p in ps if playing(p)]
    for p in active or ps[:1]:
        run("busctl", "--user", "call", p, *PLAYER, "Pause" if active else "Play")

def mpv(*cmd):
    """Command for the mpv instance started by `play`; None if it is not running."""
    try:
        with socket.socket(socket.AF_UNIX) as c:
            c.settimeout(3)
            c.connect(os.environ["XDG_RUNTIME_DIR"] + "/mpv.sock")
            f = c.makefile("rw")
            f.write(json.dumps({"command": list(cmd), "request_id": 1}) + "\n"); f.flush()
            while True:
                r = json.loads(f.readline())
                if r.get("request_id") == 1:
                    return r
    except (OSError, ValueError):
        return None

def mpris():
    ps = players()
    return next((p for p in ps if playing(p)), ps[0] if ps else None)

def media():
    title = mpv("get_property", "media-title")
    if title:
        paused = mpv("get_property", "pause") or {}
        name = title.get("data") or t("video")
        return {"title": name, "track": name, "artist": t("video"), "art": "", "music_volume": None, "playing": not paused.get("data")}
    p = mpris()
    if not p:
        return {"title": "", "track": "", "artist": "", "art": "", "music_volume": None, "playing": False}
    r = run("busctl", "--user", "--json=short", "get-property", p, *PLAYER, "Metadata")
    meta = json.loads(r)["data"] if r else {}
    get = lambda k: meta.get(k, {}).get("data") or ""
    artist = get("xesam:artist")
    artist = ", ".join(artist) if isinstance(artist, list) else artist
    track = get("xesam:title")
    volume_ = None
    if p == "org.mpris.MediaPlayer2.spotify":
        v = run("busctl", "--user", "get-property", p, *PLAYER, "Volume").split()
        volume_ = round(float(v[1]) * 100) if len(v) == 2 else None
    return {"title": " — ".join(x for x in (artist, track) if x), "track": track, "artist": artist,
            "art": get("mpris:artUrl"), "music_volume": volume_, "playing": playing(p)}

def art():
    """Cover of the current track; the player itself provides the address."""
    url = media()["art"]
    if url.startswith("file://"):
        with open(urllib.parse.unquote(url[7:]), "rb") as f: return f.read(4 << 20)
    if url.startswith("https://"):
        return urllib.request.urlopen(url, timeout=10).read(4 << 20)
    raise ValueError(t("there is no cover"))

def music_volume(value):
    v = max(0, min(int(float(value)), 100)) / 100
    run("busctl", "--user", "set-property", "org.mpris.MediaPlayer2.spotify", *PLAYER, "Volume", "d", f"{v:.2f}")

def control(what):
    """next, prev, back, fwd, stop: our mpv first, otherwise the system player."""
    if mpv("get_property", "pause"):
        if what == "stop": run("systemctl", "--user", "stop", "agent-mpv")
        else: mpv("seek", {"back": -10, "prev": -60, "fwd": 10, "next": 60}[what])
        return
    p = mpris()
    if not p: return
    if what in ("back", "fwd"):
        run("busctl", "--user", "call", p, *PLAYER, "Seek", "x", "--", str(10_000_000 if what == "fwd" else -10_000_000))
    else:
        run("busctl", "--user", "call", p, *PLAYER, {"next": "Next", "prev": "Previous", "stop": "Stop"}[what])

def search(query, n):
    n = max(1, min(int(n or 1), 10))
    return f"ytdl://ytsearch{n}:{query[:200]}" if n == 1 else youtube(query[:200], n)

def youtube(query, n):
    out = subprocess.run(["yt-dlp", "--flat-playlist", "--print", "url", f"ytsearch{n}:{query}"], capture_output=True, text=True, timeout=60).stdout.split()
    if not out: raise ValueError(t("nothing was found"))
    return out[-1]

def spotify_find(query):
    """Track, artist or playlist link. Only the address is taken from the model, and Spotify verifies it."""
    if settings()["agent"] != "claude":
        raise ValueError(t("searching Spotify by name works only with the Claude agent"))
    os.makedirs(CACHE_DIR, mode=0o700, exist_ok=True)
    r = subprocess.run([CLAUDE, "-p", "--model", "haiku", "--tools", "WebSearch",
                        "--allowedTools", "WebSearch", "--strict-mcp-config", "--setting-sources", "", "--no-session-persistence", "--output-format", "json",
                        "--system-prompt", "Search for the open.spotify.com page (track, artist, album or playlist) "
                 "that matches the request. Answer with one address from the search results and nothing else."],
                       input=query[:200], cwd=CACHE_DIR, capture_output=True, text=True, timeout=60)
    out = json.loads(r.stdout or "{}")
    usage.record_claude(out, "haiku")
    for kind, key in re.findall(r"open\.spotify\.com/(?:intl-[a-z]+/)?(track|artist|album|playlist)/([A-Za-z0-9]{22})", out.get("result", "")):
        try:
            page = f"https://open.spotify.com/{kind}/{key}"
            info = urllib.request.urlopen("https://open.spotify.com/oembed?url=" + urllib.parse.quote(page, safe=""), timeout=10)
            return f"spotify:{kind}:{key}", json.load(info).get("title", "")
        except OSError:
            continue
    raise ValueError(t("not found in Spotify"))

def spotify(query):
    found = spotify_find(query) if query else None
    run("systemctl", "--user", "stop", "agent-mpv")
    if SPOTIFY not in players():
        spawn("gtk-launch", "spotify-launcher")
        for _ in range(30):
            time.sleep(1)
            if SPOTIFY in players(): break
        else: raise ValueError(t("Spotify did not start"))
        time.sleep(3)
    for p in players():
        if p != SPOTIFY and playing(p): run("busctl", "--user", "call", p, *PLAYER, "Pause")
    if found: run("busctl", "--user", "call", SPOTIFY, *PLAYER, "OpenUri", "s", found[0])
    else: run("busctl", "--user", "call", SPOTIFY, *PLAYER, "Play")
    return found[1] if found else ""

def stop_video():
    run("systemctl", "--user", "stop", "agent-mpv")

def play(query, n):
    stop_video()
    address = query if re.match(r"https?://", query) else search(query, n)
    spawn("--unit=agent-mpv", "mpv", "--fs", f"--input-ipc-server={os.environ['XDG_RUNTIME_DIR']}/mpv.sock", "--", address)
