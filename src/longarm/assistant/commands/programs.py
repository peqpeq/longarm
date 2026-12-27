"""Programs, their windows and web sites."""
import re

import urllib.parse

from longarm.system.actions import act
from longarm.system.windows import apps, window, windows


ALIASES = {"телеграм": "telegram", "дискорд": "discord", "браузер": "firefox", "фаерфокс": "firefox", "консоль": "konsole",
           "терминал": "konsole", "файлы": "dolphin", "проводник": "dolphin", "настройки": "systemsettings",
           "клод": "claude", "спотифай": "spotify", "стим": "steam"}


def open_app(m):
    name = m[1].strip()
    name = ALIASES.get(name, name)
    found = [k for k, v in apps().items() if name in k.lower() or name in v.lower()]
    if not found: return False
    act({"action": "launch", "arg": min(found, key=len)})


def search_web(m):
    act({"action": "open_url", "arg": "https://www.google.com/search?q=" + urllib.parse.quote(m[1])})


SITES = {"ютуб": "youtube.com", "youtube": "youtube.com", "гугл": "google.com", "google": "google.com",
         "почту": "mail.google.com", "почта": "mail.google.com", "gmail": "mail.google.com", "mail": "mail.google.com",
         "гитхаб": "github.com", "github": "github.com", "календарь": "calendar.google.com", "calendar": "calendar.google.com",
         "карты": "maps.google.com", "maps": "maps.google.com", "переводчик": "translate.google.com",
         "translate": "translate.google.com", "твич": "twitch.tv", "twitch": "twitch.tv", "вики": "wikipedia.org",
         "wikipedia": "wikipedia.org"}


def open_address(address):
    act({"action": "open_url", "arg": address})


def open_site(m):
    name = m[1].strip()
    if name in SITES:
        return open_address("https://" + SITES[name])
    if re.fullmatch(r"[\w-]+(\.[\w-]+)*\.[a-z]{2,}(/\S*)?", name):
        return open_address("https://" + name)
    return False


def on_windows(op):
    """Do something with every window of the named program; unknown names are left to the assistant."""
    def run_it(m):
        name = m[1].strip()
        name = ALIASES.get(name, name)
        found = [w for w in windows() if name in f"{w['app']} {w['desktop']}".lower()]
        if not found:
            return False
        for w in found if op != "focus" else found[:1]:
            window(w["id"], op)
    return run_it
