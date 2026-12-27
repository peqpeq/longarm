"""Finding files and what to do with the results."""
import os

from longarm.assistant.commands.basics import said
from longarm.core.i18n import t
from longarm.sharing import finder


def find_files(m):
    results = finder.search(m[1])
    if not results:
        return said(t("No such file found"))
    lines = [f"{n}. {r['name']}  ({r['folder']})" for n, r in enumerate(results, 1)]
    return said("\n".join(lines + [t("Then: “open 2” or “send 2 to the phone”")]))


def open_found(m):
    found = finder.numbered(int(m[1]))
    if not found:
        return False
    finder.show(found)


def send_found(m):
    """The chat asks for a fingerprint before the file goes to the phone."""
    found = finder.numbered(int(m[1] or m[2]))
    if not found:
        return False
    return {"reply": t("Send “{}” to the phone? Confirm with a fingerprint.", os.path.basename(found)), "send_file": found}
