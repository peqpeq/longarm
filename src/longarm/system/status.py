"""What the phone shows about this computer."""
import glob, os, re, shutil, socket, time

from longarm.system import offtimer
from longarm.system.audio import sinks
from longarm.core.config import SINK, SOURCE, me
from longarm.system.waking import wake_info
from longarm.system.media import media
from longarm.system.power import lit, locked, monitors_on, night_on
from longarm.system.screen import outputs
from longarm.core.shell import run
from longarm.assistant.usage import summary

def cpu():
    def read():
        v = [int(x) for x in open("/proc/stat").readline().split()[1:9]]
        return sum(v), v[3] + v[4]
    a, ai = read(); time.sleep(0.2); b, bi = read()
    return round(100 * (1 - (bi - ai) / max(b - a, 1)))

def percent(volume_line):
    found = re.search(r"[\d.]+", volume_line)
    return round(float(found[0]) * 100) if found else None

def status():
    boxes = outputs()
    left, top = min(b[0] for b in boxes), min(b[1] for b in boxes)
    width, height = max(b[0] + b[2] for b in boxes) - left, max(b[1] + b[3] for b in boxes) - top
    speaker, mic = run("wpctl", "get-volume", SINK), run("wpctl", "get-volume", SOURCE)
    mem = dict(line.split(":", 1) for line in open("/proc/meminfo"))
    kb = lambda key: int(mem[key].split()[0])
    battery = glob.glob("/sys/class/power_supply/BAT*/capacity")
    return {
        "host": socket.gethostname(),
        "id": me(),
        "wake": wake_info(),
        "usage": summary()["today"],
        "off_in": offtimer.left(),
        "output": next((name for _, name, on in sinks() if on), ""),
        "volume": percent(speaker), "muted": "MUTED" in speaker,
        "mic": percent(mic) or 0, "mic_muted": "MUTED" in mic,
        "screens": len(boxes), "aspect": round(width / height, 2),
        "locked": locked(), "monitors": monitors_on(), "night": night_on(), "rgb": lit(),
        **media(),
        "cpu": cpu(), "mem": round(100 * (1 - kb("MemAvailable") / kb("MemTotal"))),
        "disk_free_gb": shutil.disk_usage(os.path.expanduser("~")).free // 2**30,
        "battery": int(open(battery[0]).read()) if battery else None,
    }
