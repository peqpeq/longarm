"""Signatures made with a key that only the member itself can use."""
import base64, os, secrets, subprocess, tempfile, threading, time

from longarm.core.config import KEYS_DIR, me
from longarm.core.shell import run
from longarm.core.i18n import t

# A member's secret alone is not enough for unlocking, watching the screen or sending input: those need a signature.
# A phone signs with a key that never leaves it and opens only with a fingerprint; a computer with a key file.
NONCES, SIGN_LOCK = {}, threading.Lock()


class Grants:
    """Short lived permissions handed out after a valid signature; every use extends them."""

    def __init__(self, lifetime, refusal):
        self.lifetime, self.refusal, self.until = lifetime, refusal, {}

    def new(self):
        token = secrets.token_hex(24)
        self.extend(token)
        return token

    def extend(self, token):
        self.until[token] = time.time() + self.lifetime

    def check(self, token):
        if self.until.get(token, 0) < time.time():
            raise PermissionError(t(self.refusal))
        self.extend(token)

    def revoke(self, token):
        self.until.pop(token, None)


INPUT = Grants(300, "control is closed, open the lock again")
VIEW = Grants(600, "viewing is closed: a fingerprint is needed")

FILES = Grants(300, "file search is closed: a fingerprint is needed")

def key_file(member):
    return f"{KEYS_DIR}/{os.path.basename(member)}.pub"


def challenge(member):
    with SIGN_LOCK:
        for old in [n for n, made in NONCES.items() if time.time() - made > 120]:
            del NONCES[old]
        nonce = secrets.token_hex(24)
        NONCES[nonce] = time.time()
    return {"nonce": nonce, "enrolled": os.path.exists(key_file(member))}


def enroll(member, key):
    """Remember the public key of a member. Works only once: it cannot be replaced over the network."""
    der = base64.b64decode(key)
    pem = subprocess.run(["openssl", "pkey", "-pubin", "-inform", "DER"], input=der, capture_output=True, timeout=10)
    if pem.returncode: raise PermissionError(t("unknown kind of key"))
    os.makedirs(KEYS_DIR, mode=0o700, exist_ok=True)
    with os.fdopen(os.open(key_file(member), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
        f.write(pem.stdout)
    run("notify-send", "--", "longarm", t("A phone key for control and unlocking is paired"))


def signed(member, purpose, body):
    nonce = str(body.get("nonce", ""))
    with SIGN_LOCK:
        made = NONCES.pop(nonce, 0)
    if time.time() - made > 120: raise PermissionError(t("the request is too old, try again"))
    if not os.path.exists(key_file(member)): raise PermissionError(t("no phone key is paired"))
    with tempfile.NamedTemporaryFile() as sig:
        sig.write(base64.b64decode(str(body.get("sig", "")))); sig.flush()
        ok = subprocess.run(["openssl", "dgst", "-sha256", "-verify", key_file(member), "-signature", sig.name],
                            input=f"{purpose}|{me()}|{nonce}".encode(), capture_output=True, timeout=10).returncode == 0
    if not ok: raise PermissionError(t("the phone's signature does not match"))
