"""The touchpad of the phone: one helper process that lives while it is being used."""
import os, re, subprocess, sys, threading, time

from longarm.core.config import BLOCK
from longarm.paths import helper

IDLE = 60      # seconds without input after which the helper ends
COMMAND = re.compile(r"rel -?\d{1,4}(\.\d)? -?\d{1,4}(\.\d)?|click|right|down|up|scroll -?\d{1,5}"
                     r"|key (enter|backspace|esc|tab|space|arrowup|arrowdown|arrowleft|arrowright)"
                     r"|type [0-9a-f]{1,6}(\.[0-9a-f]{1,6}){0,199}")
LOCK = threading.Lock()
helper, used = None, 0.0


def send(command):
    """False for something that is not a command."""
    global helper, used
    if not COMMAND.fullmatch(command):
        return False
    with LOCK:
        used = time.time()
        if not helper or helper.poll() is not None:
            helper = subprocess.Popen([sys.executable, helper("pointer")], stdin=subprocess.PIPE)
            threading.Thread(target=watch, args=(helper,), daemon=True).start()
        helper.stdin.write(f"{command}\n".encode())
        helper.stdin.flush()
    return True


def watch(process):
    while process.poll() is None and time.time() - used < IDLE and not os.path.exists(BLOCK):
        time.sleep(1)
    stop(process)


def stop(process=None):
    with LOCK:
        found = process or helper
        if found and found.poll() is None:
            found.terminate()
            try:
                found.wait(3)
            except subprocess.TimeoutExpired:
                found.kill()
