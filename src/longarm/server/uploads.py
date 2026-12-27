"""Saving a file the phone sends."""
import os

from longarm.core.config import settings
from longarm.core.i18n import t
from longarm.core.shell import run

LARGEST = 4 << 30


def save_upload(stream_in, name, length):
    if not 0 <= length <= LARGEST:
        raise ValueError(t("the file is too large"))
    folder = os.path.expanduser(settings()["downloads"])
    os.makedirs(folder, exist_ok=True)
    name = os.path.basename(name).lstrip(".")[:120] or "file"
    stem, ext = os.path.splitext(name)
    path, n = os.path.join(folder, name), 1
    while os.path.exists(path):
        path, n = os.path.join(folder, f"{stem}-{n}{ext}"), n + 1
    with open(path, "xb") as f:
        while length > 0:
            chunk = stream_in.read(min(length, 1 << 20))
            if not chunk:
                os.unlink(path)
                raise ValueError(t("the transfer was cut off"))
            f.write(chunk)
            length -= len(chunk)
    run("notify-send", "--", t("File from the phone"), path)
    return path
