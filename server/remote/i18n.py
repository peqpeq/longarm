"""Texts in the language of whoever is asking. The source texts are English; lang/*.json translate them."""
import json, locale, os, threading
from pathlib import Path

LANGUAGES = {"en": "English", "ru": "Русский", "et": "Eesti"}
FOLDER = Path(__file__).resolve().parents[2] / "lang"

_chosen = threading.local()      # every request is served by its own thread
_tables = {}
_default = "en"


def system_language():
    name = os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") \
        or locale.getlocale()[0] or ""
    return name[:2] if name[:2] in LANGUAGES else "en"


def set_default(language):
    """For the whole program: "" follows the system."""
    global _default
    _default = language if language in LANGUAGES else system_language()


def use(language):
    """For the current thread only, e.g. the language the phone asked in."""
    _chosen.language = language if language in LANGUAGES else None


def current():
    return getattr(_chosen, "language", None) or _default


def table(language):
    if language not in _tables:
        try:
            _tables[language] = json.loads((FOLDER / f"{language}.json").read_text())
        except (OSError, ValueError):
            _tables[language] = {}
    return _tables[language]


def t(text, *values):
    found = table(current()).get(text, text)
    return found.format(*values) if values else found
