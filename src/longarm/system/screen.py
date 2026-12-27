"""Monitor layout, screenshots and the clipboard."""
import json, subprocess, sys, tempfile, threading

from longarm.paths import helper
from longarm.core.shell import run
from longarm.core.i18n import t

CLIP = helper("clip")
SHOT_LOCK = threading.Lock()

def outputs():
    """Enabled monitors left to right as (x, y, width, height) in logical pixels."""
    found = []
    for o in json.loads(run("kscreen-doctor", "-j"))["outputs"]:
        if not o.get("enabled"): continue
        mode = next(m for m in o["modes"] if m["id"] == o["currentModeId"])["size"]
        w, h, scale = mode["width"], mode["height"], o.get("scale") or 1
        if o.get("rotation") in (2, 8): w, h = h, w
        found.append((o["pos"]["x"], o["pos"]["y"], w / scale, h / scale))
    return sorted(found)

def screen(monitor):
    """JPEG frame: 0 is all monitors, 1.. a single one."""
    with SHOT_LOCK, tempfile.TemporaryDirectory() as d:
        png, jpg = d + "/s.png", d + "/s.jpg"
        subprocess.run(["spectacle", "-b", "-n", "-f", "-o", png], timeout=20, capture_output=True)
        vf = "scale='min(1600,iw)':-2"
        boxes = outputs()
        if 0 < monitor <= len(boxes):
            x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
            W, H = max(b[0] + b[2] for b in boxes) - x0, max(b[1] + b[3] for b in boxes) - y0
            x, y, w, h = boxes[monitor - 1]
            vf = f"crop=iw*{w / W}:ih*{h / H}:iw*{(x - x0) / W}:ih*{(y - y0) / H}," + vf
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", png, "-vf", vf, "-q:v", "5", jpg], timeout=20, check=True)
        return open(jpg, "rb").read()

def clip_get():
    r = subprocess.run([sys.executable, CLIP, "get"], capture_output=True, timeout=15)
    if r.returncode: raise ValueError(r.stderr.decode(errors="replace").strip()[-200:] or t("the clipboard cannot be read"))
    return json.loads(r.stdout)

def clip_set(data, mime="text"):
    """The Wayland clipboard owner has to stay alive, so it runs as a separate unit."""
    p = subprocess.Popen(["systemd-run", "--user", "--collect", "--quiet", "--pipe", sys.executable, CLIP, "set", mime],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    p.stdin.write(data.encode() if isinstance(data, str) else data); p.stdin.close()
    if p.stdout.readline().strip() != b"ok": raise ValueError(t("the clipboard was not written"))
    threading.Thread(target=p.wait, daemon=True).start()

def clip_set_image(data):
    """Any image format from the phone goes into the clipboard as PNG."""
    png = subprocess.run(["ffmpeg", "-v", "error", "-i", "-", "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"],
                         input=data, capture_output=True, timeout=30, check=True).stdout
    clip_set(png, "image/png")
