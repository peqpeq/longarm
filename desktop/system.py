"""The parts of the system the app manages: the service, the firewall and installing on the phone."""
import os, shutil, subprocess
from pathlib import Path

from remote import config
from remote.i18n import t

ROOT = Path(__file__).resolve().parent.parent
SERVICE = "phone-remote"


def run(*command, timeout=15):
    """(succeeded, output)"""
    try:
        r = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
        return r.returncode == 0, (r.stdout + r.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, str(e)


def active():
    return run("systemctl", "--user", "is-active", SERVICE)[0]


def service(verb):
    return run("systemctl", "--user", verb, SERVICE)


def first_run():
    """Nothing to set up by hand: switch the service on the first time the app is opened."""
    marker = Path(config.CONFIG_DIR) / "started"
    if not marker.exists():
        run("systemctl", "--user", "daemon-reload")
        if run("systemctl", "--user", "enable", "--now", SERVICE)[0]:
            marker.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            marker.touch()


def blocked():
    return os.path.exists(config.BLOCK)


def toggle_block():
    path = Path(config.BLOCK)
    if path.exists():
        path.unlink()
    else:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        path.touch()


def apk():
    """The phone app shipped with the package, or built in the source tree."""
    return next((p for p in (ROOT / "longarm.apk", ROOT / "app/build/remote.apk") if p.exists()), None)


def install_apk():
    if not shutil.which("adb"):
        return False, t("adb is not installed (package android-tools).")
    return run("adb", "install", "--no-incremental", "-r", str(apk()), timeout=120)


def firewall_present():
    return shutil.which("firewall-cmd") is not None and run("systemctl", "is-active", "firewalld")[0]


def open_port():
    """Let devices of the Tailscale network reach the service. The system asks for the password itself."""
    rule = f'rule family="ipv4" source address="100.64.0.0/10" port port="{config.PORT}" protocol="tcp" accept'
    return run("pkexec", "sh", "-c", f"firewall-cmd --permanent --add-rich-rule='{rule}' && firewall-cmd --reload",
               timeout=120)
