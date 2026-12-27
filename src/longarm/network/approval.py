"""Requests that need dangerous commands wait here until the owner confirms each with a fingerprint on the phone."""
import secrets, threading, time

from longarm.network import security
from longarm.core.i18n import t

KEPT = 300      # seconds the owner has to confirm
PENDING = {}
LOCK = threading.Lock()


def hold(member, text, chosen, chat, file=None):
    """Remember what was asked; the answer is the id to confirm."""
    ident = secrets.token_hex(12)
    with LOCK:
        for old in [k for k, v in PENDING.items() if time.time() - v["made"] > KEPT]:
            del PENDING[old]
        PENDING[ident] = {"member": member, "text": text, "chosen": chosen, "chat": chat, "made": time.time(),
                          "confirmed": False, "file": file}
    return ident


def waiting(member, ident):
    found = PENDING.get(ident)
    if not found or found["member"] != member or time.time() - found["made"] > KEPT:
        raise PermissionError(t("the request is too old, try again"))
    return found


def confirm(member, ident, body):
    """The signature can only be made after a fingerprint or the phone's password."""
    security.signed(member, "danger", body)
    with LOCK:
        waiting(member, ident)["confirmed"] = True


def take(member, ident):
    """A confirmed request, once."""
    with LOCK:
        found = waiting(member, ident)
        if not found["confirmed"]:
            raise PermissionError(t("this request was not confirmed"))
        del PENDING[ident]
    return found
