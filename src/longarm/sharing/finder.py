"""Finding files of the owner by name. Hidden folders, and what git ignores, are never searched."""
import datetime, os, re, secrets, subprocess

from longarm.sharing import outbox
from longarm.core.config import require
from longarm.core.i18n import t
from longarm.core.shell import run

HOME = os.path.expanduser("~")
SHOWN = 15
KINDS = {      # a word of the phrase that narrows the search to such files
    r"фото\w*|картинк\w*|изображени\w*|photos?|pictures?|foto\w*|pilt\w*": "jpg jpeg png webp heic gif",
    r"видео\w*|videos?": "mp4 mkv webm mov avi",
    r"музык\w*|песн\w*|music|songs?|muusika|laul\w*": "mp3 flac ogg m4a wav opus",
    r"документ\w*|documents?|dokument\w*": "pdf doc docx odt txt md xls xlsx ods ppt pptx odp",
}
WHEN = {r"сегодня\w*|today|tanane|täna\w*": 0, r"вчера\w*|yesterday|eile\w*": 1}
FOUND = {}      # id -> path: only what a search returned can be opened or sent
LAST = []       # the ids of the last search, for "open 2"


def parse(query):
    """(words of the name, allowed endings, the day the file was changed)."""
    words, endings, day = [], set(), None
    for word in query.lower().replace("ё", "е").split():
        if word == "за":
            continue
        kind = next((ends for pattern, ends in KINDS.items() if re.fullmatch(pattern, word)), None)
        ago = next((n for pattern, n in WHEN.items() if re.fullmatch(pattern, word)), None)
        if kind:
            endings.update("." + e for e in kind.split())
        elif ago is not None:
            day = datetime.date.today() - datetime.timedelta(ago)
        else:
            words.append(word)
    return words, endings, day


def spelled(word):
    """A pattern that does not care whether the name has е or ё."""
    return re.escape(word).replace("е", "[её]")


def search(query):
    require("files")
    words, endings, day = parse(query[:100])
    if not (words or endings or day):
        return []
    listed = subprocess.run(["fd", "--type", "f", "--ignore-case", "--print0", "--exclude", "node_modules", "--",
                             spelled(words[0]) if words else ".", HOME], capture_output=True, timeout=20).stdout
    matches = []
    for raw in listed.split(b"\0"):
        path = raw.decode(errors="replace")
        name = os.path.basename(path)
        if not name or not all(re.search(spelled(w), name, re.I) for w in words):
            continue
        if endings and os.path.splitext(name)[1].lower() not in endings:
            continue
        try:
            about = os.stat(path)
        except OSError:
            continue
        if day and datetime.date.fromtimestamp(about.st_mtime) != day:
            continue
        matches.append((about.st_mtime, about.st_size, path))
    FOUND.clear()
    LAST.clear()
    results = []
    for _, size, path in sorted(matches, reverse=True)[:SHOWN]:      # the newest first
        ident = secrets.token_hex(8)
        FOUND[ident] = path
        LAST.append(ident)
        folder = os.path.dirname(path).replace(HOME, "~", 1)
        results.append({"id": ident, "name": os.path.basename(path), "folder": folder, "size": size})
    return results


def path(ident):
    found = FOUND.get(ident)
    if not found or not os.path.isfile(found):
        raise ValueError(t("search again: this file is not in the last results"))
    return found


def numbered(number):
    """The path of a line of the last results, or None."""
    return path(LAST[number - 1]) if 0 < number <= len(LAST) else None


def show(found):
    """Open on the computer with its usual program. Launchers and programs are only shown in their folder."""
    require("files")
    if found.endswith(".desktop") or os.access(found, os.X_OK):
        found = os.path.dirname(found)
    run("systemd-run", "--user", "--collect", "-q", "xdg-open", found)


def offer(found):
    """Put it among the files the phone can download; returns its id there."""
    require("files")
    outbox.add([found])
    real = os.path.realpath(found)
    return next(item["id"] for item in outbox.load() if item["path"] == real)
