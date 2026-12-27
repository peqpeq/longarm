"""Running external programs."""
import subprocess

def run(*a):
    return subprocess.run(a, capture_output=True, text=True, timeout=10).stdout.strip()

def spawn(*a):
    subprocess.run(["systemd-run", "--user", "--collect", "--quiet", *a], timeout=10, check=True)

def later(*cmd):
    subprocess.Popen(["sh", "-c", "sleep 1; " + " ".join(cmd)])
