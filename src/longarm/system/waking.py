"""Network facts about this computer and waking the other one."""
import json, os, re, socket

from longarm.network import net
from longarm.core.shell import run
from longarm.core.i18n import t


def wake_info():
    """MAC and broadcast address of the wired (else wireless) card, for the phone to wake this computer."""
    cards = []
    for link in json.loads(run("ip", "-j", "-4", "addr") or "[]"):
        name = link.get("ifname", "")
        broadcast = next((a["broadcast"] for a in link.get("addr_info", []) if "broadcast" in a), None)
        if broadcast and os.path.exists(f"/sys/class/net/{name}/device"):
            wireless = os.path.exists(f"/sys/class/net/{name}/wireless")
            with open(f"/sys/class/net/{name}/address") as f:
                cards.append((wireless, {"mac": f.read().strip(), "broadcast": broadcast}))
    return min(cards, key=lambda card: card[0])[1] if cards else None


def wake(host):
    other = net.computer(host) or {}
    mac = other.get("mac", "").replace("-", ":").strip()
    if not re.fullmatch(r"([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}", mac):
        raise ValueError(t("the network address of this computer is unknown"))
    packet = b"\xff" * 6 + bytes.fromhex(mac.replace(":", "")) * 16
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        for address in ["255.255.255.255"] + re.findall(r"brd ([0-9.]+)", run("ip", "-4", "addr")):
            s.sendto(packet, (address, 9))
