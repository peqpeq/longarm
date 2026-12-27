"""Service token and the phone signature."""
import base64, os, secrets, subprocess, tempfile, threading, time

from .config import PHONE_KEY, TOKEN_FILE, me
from .shell import run
from .i18n import t

# The token alone is not enough for unlocking, watching the screen or sending input: those need a signature
# made with a key that never leaves the phone and opens only with a fingerprint. New phone: delete PHONE_KEY.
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

def challenge():
    with SIGN_LOCK:
        for old in [n for n, t in NONCES.items() if time.time() - t > 120]:
            del NONCES[old]
        nonce = secrets.token_hex(24)
        NONCES[nonce] = time.time()
    return {"nonce": nonce, "enrolled": os.path.exists(PHONE_KEY)}

def enroll(key):
    """Remember the phone public key. Works only once: it cannot be replaced over the network."""
    der = base64.b64decode(key)
    pem = subprocess.run(["openssl", "pkey", "-pubin", "-inform", "DER"], input=der, capture_output=True, timeout=10)
    if pem.returncode: raise PermissionError(t("unknown kind of key"))
    with os.fdopen(os.open(PHONE_KEY, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
        f.write(pem.stdout)
    run("notify-send", "--", "longarm", t("A phone key for control and unlocking is paired"))

def signed(purpose, body):
    nonce = str(body.get("nonce", ""))
    with SIGN_LOCK:
        made = NONCES.pop(nonce, 0)
    if time.time() - made > 120: raise PermissionError(t("the request is too old, try again"))
    if not os.path.exists(PHONE_KEY): raise PermissionError(t("no phone key is paired"))
    with tempfile.NamedTemporaryFile() as sig:
        sig.write(base64.b64decode(str(body.get("sig", "")))); sig.flush()
        ok = subprocess.run(["openssl", "dgst", "-sha256", "-verify", PHONE_KEY, "-signature", sig.name],
                            input=f"{purpose}|{me()}|{nonce}".encode(), capture_output=True, timeout=10).returncode == 0
    if not ok: raise PermissionError(t("the phone's signature does not match"))

def token():
    path = TOKEN_FILE
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT, 0o600), "w") as f:
            f.write(secrets.token_urlsafe(32))
    return open(path).read().strip()
