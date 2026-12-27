"""The touchpad of the phone: one helper process that lives while it is being used."""
import os, re, subprocess, sys, threading, time

from longarm.core.config import BLOCK
from longarm.paths import helper

IDLE = 60      # seconds without input after which the helper ends
COMMAND = re.compile(r"rel -?\d{1,4}(\.\d)? -?\d{1,4}(\.\d)?|click|right|down|up|scroll -?\d{1,5}"
                     r"|key (enter|backspace|esc|tab|space|arrowup|arrowdown|arrowleft|arrowright)"
                     r"|type [0-9a-f]{1,6}(\.[0-9a-f]{1,6}){0,199}")
LOCK = threading.Lock()
running, used = None, 0.0


def send(command):
    """False for something that is not a command."""
    global running, used
    if not COMMAND.fullmatch(command):
        return False
    with LOCK:
        used = time.time()
        if not running or running.poll() is not None:
            running = subprocess.Popen([sys.executable, helper("pointer")], stdin=subprocess.PIPE)
            threading.Thread(target=watch, args=(running,), daemon=True).start()
        running.stdin.write(f"{command}\n".encode())
        running.stdin.flush()
    return True


def watch(process):
    while process.poll() is None and time.time() - used < IDLE and not os.path.exists(BLOCK):
        time.sleep(1)
    stop(process)


def stop(process=None):
    with LOCK:
        found = process or running
        if found and found.poll() is None:
            found.terminate()
            try:
                found.wait(3)
            except subprocess.TimeoutExpired:
                found.kill()
