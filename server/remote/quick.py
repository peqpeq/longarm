"""Commands done at once, without any model and without tokens: (pattern, what to do)."""
import os, re, threading, time, urllib.parse

import discordctl
from . import finder, offtimer, power, scenes
from .actions import act
from .audio import level, sinks, volume
from .config import me
from .i18n import t
from .media import media
from .screen import clip_get
from .shell import run
from .status import cpu
from .windows import apps, window, windows

ALIASES = {"телеграм": "telegram", "дискорд": "discord", "браузер": "firefox", "фаерфокс": "firefox", "консоль": "konsole",
           "терминал": "konsole", "файлы": "dolphin", "проводник": "dolphin", "настройки": "systemsettings",
           "клод": "claude", "спотифай": "spotify", "стим": "steam"}

def do(kind, arg=""):
    return lambda m: act({"action": kind, "arg": m[arg] if isinstance(arg, int) else arg})

def confirm(kind):
    ask = lambda m: {"reply": t("Please confirm"), "confirm": [{"target": me(), "action": kind}]}
    ask.confirms = True
    return ask

def state(kind, on, is_on):
    return lambda m: None if is_on() == on else act({"action": kind, "arg": "on" if on else "off"})

def open_app(m):
    name = m[1].strip()
    name = ALIASES.get(name, name)
    found = [k for k, v in apps().items() if name in k.lower() or name in v.lower()]
    if not found: return False
    act({"action": "launch", "arg": min(found, key=len)})

def search_web(m):
    act({"action": "open_url", "arg": "https://www.google.com/search?q=" + urllib.parse.quote(m[1])})

def play_scene(name):
    return lambda m: scenes.play(name)

def voice(what, arg=None):
    def run_it(m):
        try:
            return {"reply": getattr(discordctl, what)(*(() if arg is None else (m[arg] or "",)))}
        except (ValueError, OSError) as e:
            return {"reply": str(e)}
    return run_it

# phrases that run at once, without a model: (pattern, what to do)
RULES = [
    (r"(я )?(ухожу|ушел|ушла|отошел|отошла|уезжаю)", do("away")),
    (r"(?:выйди|отключись|ливни|выйти) (?:из|с) (?:голосового|войса|канала|звонка|дискорда)(?: .*)?|положи трубку", voice("leave")),
    (r"(?:зайди|подключись|присоединись|заходи|го) (?:в|к) (?:голосовой|войс|голосовому|войсу|дискорд)(?: канал[уе]?)?(?: (.+))?", voice("join", 1)),
    (r"(?:позвони|набери) (.+?)(?: (?:в|по) (?:дискорд[уе]?|discord))?", voice("call", 1)),
    (r"(пауза|стоп|продолжи|плей|pause|play)", do("pause")),
    (r"(громче|погромче)", lambda m: volume("10%+")), (r"(тише|потише)", lambda m: volume("10%-")),
    (r"(?:сделай )?громкость (?:на )?(\d{1,3}) ?%?", do("volume", 1)),
    (r"(без звука|выключи звук|включи звук|мут)", do("mute")),
    (r"(?:выключи|включи|замуть|отключи) микрофон", do("mic_mute")),
    (r"(переключи|смени) (звук|выход|динамики|наушники)", do("output")),
    (r"(следующ(ий|ая|ее)( трек| песн[яю]| видео)?|дальше|next)", do("next")),
    (r"(предыдущ(ий|ая|ее)( трек| песн[яю]| видео)?|верни (трек|песню))", do("prev")),
    (r"перемотай( вперед)?", do("fwd")), (r"перемотай назад", do("back")),
    (r"(выключи|закрой) видео", do("stop_video")),
    (r"(выключи|погаси|офни|офнуть|отключи) (мониторы|экраны)", do("monitors", "off")),
    (r"включи (мониторы|экраны)", do("monitors", "on")),
    (r"(заблокируй|залочь|лок)( комп| компьютер| экран)?", do("lock")),
    (r"разблокируй( комп| компьютер| экран)?", confirm("unlock")),
    (r"(усыпи( комп| компьютер)?|спать|в сон)", confirm("sleep")),
    (r"(перезагрузи|ребутни)( комп| компьютер)?", confirm("reboot")),
    (r"выключи (комп|компьютер)", confirm("poweroff")),
    (r"включи ночной (свет|режим)", state("night_light", True, power.night_on)),
    (r"выключи ночной (свет|режим)", state("night_light", False, power.night_on)),
    (r"включи подсветку", do("rgb", "on")), (r"выключи подсветку", do("rgb", "off")),
    (r"(?:сделай )?яркость (?:на )?(\d{1,3}) ?%?", do("brightness", 1)),
    (r"(что на экране|покажи (мне )?экран|скрин|скриншот|сделай скриншот)", lambda m: {"reply": "Вот экран", "screen": me()}),
    (r"(покажи рабочий стол|сверни все|сверни все окна)", do("show_desktop")),
    (r"(?:включи )?(?:музыку|спотифай|spotify)(?: в (?:спотифай|spotify))?", do("spotify")),
    (r"(?:включи|поставь) (.+?) (?:в|на) (?:спотифай|spotify)", do("spotify", 1)),
    (r"(?:включи|поставь|найди) (.+?) на (?:ютубе|youtube|ютуб)", do("play", 1)),
    (r"(?:загугли|поищи в гугле|найди в гугле) (.+)", search_web),
    (r"(?:включи |запусти )?(?:режим|сценарий) (?:кино|фильма?)|кино(режим)?", play_scene("movie")),
    (r"(?:включи |запусти )?(?:режим|сценарий) игр[ыа]|игровой режим", play_scene("game")),
    (r"(?:включи |запусти )?(?:режим|сценарий) (?:сна|спать)", play_scene("night")),
    (r"(?:movie|cinema|film) (?:mode|scene)|(?:kino|filmi)režiim", play_scene("movie")),
    (r"game (?:mode|scene)|mängurežiim", play_scene("game")),
    (r"(?:sleep|night) (?:mode|scene)|öörežiim", play_scene("night")),
    (r"(?:открой|запусти) (.+)", open_app),
]

# the same things said in English and Estonian
RULES += [
    (r"(i('m| am) (leaving|away)|ma lahkun|lähen ära)", do("away")),
    (r"(pause|play|stop|resume|paus|mängi|peata|jätka)", do("pause")),
    (r"(louder|volume up|valjemaks|valjemini)", lambda m: volume("10%+")),
    (r"(quieter|volume down|vaiksemaks|vaiksemalt)", lambda m: volume("10%-")),
    (r"(?:set )?(?:volume|helitugevus) (?:to )?(\d{1,3}) ?%?", do("volume", 1)),
    (r"(mute|unmute|vaigista|hääletu)", do("mute")),
    (r"(switch|change) (audio|sound)( output)?|vaheta (heli|heliväljundit)", do("output")),
    (r"(next( track| song| video)?|järgmine( lugu)?)", do("next")),
    (r"(previous( track| song| video)?|eelmine( lugu)?)", do("prev")),
    (r"(turn off|switch off) (the )?(monitors|screens)|monitors off|lülita (monitorid|ekraanid) välja", do("monitors", "off")),
    (r"(turn on|switch on) (the )?(monitors|screens)|monitors on|lülita (monitorid|ekraanid) sisse", do("monitors", "on")),
    (r"lock( the)?( computer| screen| pc)?|lukusta( arvuti| ekraan)?", do("lock")),
    (r"unlock( the)?( computer| screen| pc)?|ava (arvuti|ekraan)", confirm("unlock")),
    (r"(sleep|go to sleep|unerežiim|pane magama)", confirm("sleep")),
    (r"(reboot|restart)( the)?( computer| pc)?|taaskäivita( arvuti)?", confirm("reboot")),
    (r"(shut down|power off)( the)?( computer| pc)?|lülita arvuti välja", confirm("poweroff")),
    (r"turn on (the )?night light|lülita öövalgus sisse", state("night_light", True, power.night_on)),
    (r"turn off (the )?night light|lülita öövalgus välja", state("night_light", False, power.night_on)),
    (r"turn on (the )?backlight|lülita taustvalgus sisse", do("rgb", "on")),
    (r"turn off (the )?backlight|lülita taustvalgus välja", do("rgb", "off")),
    (r"(what is on the screen|what's on the screen|show( me)?( the)? screen|screenshot|mis (on )?ekraanil|näita ekraani)\??",
     lambda m: {"reply": t("Here is the screen"), "screen": me()}),
    (r"(show (the )?desktop|minimize (all|everything)|minimeeri kõik|näita töölauda)", do("show_desktop")),
    (r"(play (some )?music|mängi muusikat|pane muusika)", do("spotify")),
    (r"(?:open|launch|start|ava|käivita) (.+)", open_app),
]


TIMERS = []
UNITS = {"с": 1, "сек": 1, "секунд": 1, "секунду": 1, "секунды": 1, "мин": 60, "минут": 60, "минуту": 60, "минуты": 60,
         "ч": 3600, "час": 3600, "часа": 3600, "часов": 3600, "sec": 1, "second": 1, "seconds": 1, "min": 60, "minute": 60,
         "minutes": 60, "hour": 3600, "hours": 3600, "sekundi": 1, "minuti": 60, "tunni": 3600}
SITES = {"ютуб": "youtube.com", "youtube": "youtube.com", "гугл": "google.com", "google": "google.com",
         "почту": "mail.google.com", "почта": "mail.google.com", "gmail": "mail.google.com", "mail": "mail.google.com",
         "гитхаб": "github.com", "github": "github.com", "календарь": "calendar.google.com", "calendar": "calendar.google.com",
         "карты": "maps.google.com", "maps": "maps.google.com", "переводчик": "translate.google.com",
         "translate": "translate.google.com", "твич": "twitch.tv", "twitch": "twitch.tv", "вики": "wikipedia.org",
         "wikipedia": "wikipedia.org"}


def said(text):
    return {"reply": text}


def open_address(address):
    act({"action": "open_url", "arg": address})


def open_site(m):
    name = m[1].strip()
    if name in SITES:
        return open_address("https://" + SITES[name])
    if re.fullmatch(r"[\w-]+(\.[\w-]+)*\.[a-z]{2,}(/\S*)?", name):
        return open_address("https://" + name)
    return False


def active(op):
    return lambda m: window("active", op)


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


def louder(sign):
    return lambda m: volume(f"{min(int(m[1]), 100)}%{sign}")


def shortcut(name):
    """A KDE shortcut pressed for the user."""
    return lambda m: run("busctl", "--user", "call", "org.kde.kglobalaccel", "/component/kwin",
                         "org.kde.kglobalaccel.Component", "invokeShortcut", "s", name) and None


def next_layout(m):
    run("busctl", "--user", "call", "org.kde.keyboard", "/Layouts", "org.kde.KeyboardLayouts", "switchToNextLayout")


def power_mode(profile):
    def run_it(m):
        run("powerprofilesctl", "set", profile)
    return run_it


def tell_power_mode(m):
    names = {"performance": t("performance"), "balanced": t("balanced"), "power-saver": t("power saving")}
    mode = run("powerprofilesctl", "get")
    return said(t("Power mode: {}", names.get(mode, mode)))


HEADPHONES = r"head|phone|buds|науш|гарнитур|hyperx|cloud|arctis|kraken"
SPEAKERS = r"speaker|колон|analog|аналог|встроенн|built-in"


def output(pattern, without=None):
    """Sound to the first output whose name fits; if none does, the assistant is asked."""
    def run_it(m):
        wanted = pattern or re.escape(m[1].strip())
        for ident, name, selected in sinks():
            if re.search(wanted, name, re.I) and not (without and re.search(without, name, re.I)):
                if not selected:
                    run("wpctl", "set-default", ident)
                return said(t("Sound goes to {}", name))
        return False
    return run_it


def only_monitor(which):
    return lambda m: scenes.monitors(which)


def tell_status(m):
    mem = dict(line.split(":", 1) for line in open("/proc/meminfo"))
    kb = lambda key: int(mem[key].split()[0])
    used = round(100 * (1 - kb("MemAvailable") / kb("MemTotal")))
    return said(t("CPU {}%, memory {}%, {} GB free on disk", cpu(), used, free_space()))


def free_space():
    import os, shutil
    return shutil.disk_usage(os.path.expanduser("~")).free // 2**30


def tell_playing(m):
    now = media()
    return said(now["title"] + ("" if now["playing"] else " ⏸") if now["title"] else t("Nothing is playing"))


def tell_windows(m):
    return said("\n".join(f"• {w['title'][:50] or w['app']}" for w in windows()[:12]) or t("No open windows"))


def tell_clipboard(m):
    return said(clip_get().get("text") or t("The computer's clipboard is empty"))


def to_clipboard(m):
    act({"action": "clipboard", "arg": m[1]})


def message(m):
    act({"action": "notify", "arg": m[1]})


def seconds(count, unit):
    return int(count or 1) * UNITS[unit]


def later(delay, job):
    """Held in memory: a restart of the service forgets it."""
    if not 0 < delay <= 24 * 3600:
        return False
    timer = threading.Timer(delay, job)
    timer.daemon = True
    TIMERS.append(timer)
    timer.start()


def delayed(count, unit, phrase):
    """Another instant command, later. Those that need a confirmation are not scheduled."""
    for pattern, do in RULES:
        m = re.fullmatch(pattern, phrase)
        if m and do not in (in_time, then_in):
            if getattr(do, "confirms", False):
                return said(t("Sleep, reboot and shutdown are not done on a timer: they need your confirmation"))
            delay = seconds(count, unit)
            if later(delay, lambda: do(m)) is False:
                return False
            return said(t("I will do it at {}", time.strftime("%H:%M", time.localtime(time.time() + delay))))
    return False


def in_time(m):
    return delayed(m[1], m[2], m[3])


def then_in(m):
    return delayed(m[2], m[3], m[1])


def cancel_timers(m):
    offtimer.cancel()
    for timer in TIMERS:
        timer.cancel()
    TIMERS.clear()
    return said(t("Timers are cancelled"))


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


def off_later(m):
    """The phone asks to confirm before the timer is set."""
    minutes = seconds(m[1], m[2]) // 60
    if not 1 <= minutes <= offtimer.LONGEST:
        return False
    return {"reply": t("Please confirm"), "confirm": [{"target": me(), "action": f"off-in:{minutes}"}]}


OFF = r"(?:выключи(?: комп| компьютер)?|выключение|shut ?down|power off|lulita arvuti valja|lülita arvuti välja)"


def shutdown_rules():
    """"shut down in 40 minutes" in either order."""
    number, unit = r"(\d+)? ?", r"(%s)" % "|".join(sorted(UNITS, key=len, reverse=True))
    return [(rf"{OFF} (?:через|in|after) {number}{unit}", off_later),
            (rf"(?:через|in|after) {number}{unit} {OFF}", off_later),
            (rf"{number}{unit} pärast {OFF}|{OFF} {number}{unit} pärast",
             lambda m: off_later([None, m[1] or m[3], m[2] or m[4]])),
            (r"(?:отмени|сбрось) выключение|cancel (?:the )?shutdown|tühista väljalülitamine", cancel_timers)]


RULES[:0] = shutdown_rules()

# these come first: "open 2" is not the name of a program
RULES[:0] = [
    (r"(?:найди|поищи|find|otsi) (?:мне |me |mulle )?(?:файл[ыа]? |files? |fail[ie]? )(.+)", find_files),
    (r"(?:найди|поищи|find|otsi) (?:мне |me |mulle )?((?:фото|фотк|картинк|видео|документ|музык|песн|photo|picture|video|document|music|song|foto|pilt|dokument|muusika|laul)\w*(?: .+)?)", find_files),
    (r"(?:открой|open|ava) (\d{1,2})", open_found),
    (r"(?:отправь|скинь|send|saada) (\d{1,2})(?: (?:на телефон|мне|to (?:the |my )?phone|telefoni))?|(?:отправь|скинь) на телефон (\d{1,2})", send_found),
]


def help_text(m):
    return said("\n".join([
        t("Free commands, for example:"),
        t("• pause, next, louder, volume 40, mute, headphones, speakers"),
        t("• close window, minimize, full screen, window left, next desktop, all windows"),
        t("• open steam, close telegram, open youtube"),
        t("• lock, monitors off, only the right monitor, night light on, cinema mode"),
        t("• performance mode, change layout, screenshot"),
        t("• what is playing, status, open windows"),
        t("• find file report, open 2, send 2 to the phone"),
        t("• in 10 minutes pause, cancel timers"),
    ]))


NUMBER, UNIT = r"(\d+)? ?", r"(%s)" % "|".join(sorted(UNITS, key=len, reverse=True))
MORE = [
    # timers
    (rf"(?:через|in|after) {NUMBER}{UNIT} (.+)", in_time),
    (rf"(.+) (?:через|in|after) {NUMBER}{UNIT}", then_in),
    (rf"{NUMBER}{UNIT} pärast (.+)", in_time),
    (r"(?:отмени|сбрось) (?:все )?таймер(?:ы)?|cancel (?:all )?timers?|tühista taimerid", cancel_timers),
    # windows
    (r"(?:закрой)(?: это| активное)? окно|close (?:this |the )?window|sulge aken", active("close")),
    (r"сверни(?: это)?(?: окно)?|minimize(?: this)?(?: window)?|minimeeri(?: aken)?", active("minimize")),
    (r"разверни(?: это)?(?: окно)?|maximize(?: this)?(?: window)?|maksimeeri(?: aken)?", active("maximize")),
    (r"(?:перенеси|перемести|кинь)(?: окно)? на (?:другой|второй) (?:монитор|экран)|move (?:the )?window(?: to (?:the )?other (?:monitor|screen))?"
     r"|liiguta aken(?: teisele ekraanile)?", active("move")),
    (r"(?:окно )?на весь экран|(?:сделай )?(?:во )?весь экран|fullscreen|full screen|täisekraan", shortcut("Window Fullscreen")),
    (r"(?:окно |прижми (?:окно )?)?(?:влево|на левую половину)|(?:window |snap )?left half|aken vasakule", shortcut("Window Quick Tile Left")),
    (r"(?:окно |прижми (?:окно )?)?(?:вправо|на правую половину)|(?:window |snap )?right half|aken paremale", shortcut("Window Quick Tile Right")),
    (r"(?:покажи )?все окна|обзор окон|overview|show all windows|näita kõiki aknaid", shortcut("Overview")),
    (r"(?:следующий|другой) (?:рабочий )?стол|next desktop|järgmine töölaud", shortcut("Switch to Next Desktop")),
    (r"предыдущий (?:рабочий )?стол|previous desktop|eelmine töölaud", shortcut("Switch to Previous Desktop")),
    # keyboard, monitors and power
    (r"(?:смени|переключи|поменяй) (?:раскладку|язык(?: ввода| клавиатуры)?)|(?:switch|change) (?:keyboard )?layout|vaheta klaviatuuri", next_layout),
    (r"(?:оставь )?только правый (?:монитор|экран)|(?:only the )?right monitor only|ainult parem monitor", only_monitor("right")),
    (r"(?:оставь )?только левый (?:монитор|экран)|(?:only the )?left monitor only|ainult vasak monitor", only_monitor("left")),
    (r"(?:включи )?(?:оба|все) (?:монитора|мониторы|экрана|экраны)|(?:both|all) monitors(?: on)?|mõlemad monitorid", only_monitor("all")),
    (r"(?:включи )?(?:режим )?производительност[ьи]|performance mode|jõudlusrežiim", power_mode("performance")),
    (r"(?:включи )?(?:режим )?энергосбережени[яе]|тихий режим|power sav(?:er|ing)(?: mode)?|säästurežiim", power_mode("power-saver")),
    (r"(?:включи )?(?:обычный|сбалансированный) режим|balanced mode|tavarežiim", power_mode("balanced")),
    (r"(?:какой )?режим питания|power mode|toiterežiim", tell_power_mode),
    (r"яркость на минимум|min brightness", lambda m: act({"action": "brightness", "arg": 0})),
    # sound
    (r"(?:(?:включи|переключи на|звук на|звук в) )?наушники|(?:sound to )?headphones|kõrvaklapid", output(HEADPHONES)),
    (r"(?:(?:включи|переключи на|звук на) )?(?:колонки|динамики)|(?:sound to )?speakers|kõlarid", output(SPEAKERS, HEADPHONES)),
    (r"(?:звук на|переключи звук на|sound to|heli) (.+)", output(None)),
    (r"(?:громче|погромче) на (\d{1,3}) ?%?|louder by (\d{1,3})", louder("+")),
    (r"(?:тише|потише) на (\d{1,3}) ?%?", louder("-")),
    (r"(?:громкость )?на максимум|максимальная громкость|(?:max|full) volume|maksimaalne helitugevus", lambda m: volume("100%")),
    (r"громкость (?:на )?половину|half volume|pool helitugevust", lambda m: volume("50%")),
    (r"(?:громкость )?микрофона? (?:на )?(\d{1,3}) ?%?|(?:set )?mic(?:rophone)? (?:to )?(\d{1,3})",
     lambda m: act({"action": "mic_volume", "arg": m[1] or m[2]})),
    (r"яркость на максимум|max brightness", lambda m: act({"action": "brightness", "arg": 100})),
    # questions about the computer
    (r"статус|состояние компа|как комп|status|how is the (?:computer|pc)|arvuti olek", tell_status),
    (r"сколько (?:свободного )?места(?: на диске)?|free (?:disk )?space|vaba ruum",
     lambda m: said(t("{} GB free on disk", free_space()))),
    (r"что (?:сейчас )?играет|что за (?:песня|трек)|what(?:'s| is) playing|mis mängib", tell_playing),
    (r"какие окна(?: открыты)?|список окон|что открыто|(?:list )?open windows|avatud aknad", tell_windows),
    (r"(?:какая )?громкость|volume|helitugevus", lambda m: said(level())),
    # clipboard and messages
    (r"что в буфере(?: обмена)?|what(?:'s| is) (?:in|on) the clipboard|mis on lõikelaual", tell_clipboard),
    (r"(?:скопируй|в буфер) (.+)|copy (.+)", lambda m: act({"action": "clipboard", "arg": m[1] or m[2]})),
    (r"(?:напиши на (?:комп|экран)|выведи сообщение) (.+)|show message (.+)", lambda m: act({"action": "notify", "arg": m[1] or m[2]})),
    # sites
    (r"(?:открой|зайди на|open|go to|ava) (.+)", open_site),
    # programs by name; the last ones, so that everything more exact comes first
    (r"(?:закрой|выруби|close|quit|sulge) (.+)", on_windows("close")),
    (r"(?:сверни|minimize|minimeeri) (.+)", on_windows("minimize")),
    (r"(?:переключись на|покажи|switch to|focus|lülitu) (.+)", on_windows("focus")),
    (r"(?:что ты умеешь|что ты можешь|команды|помощь|help|commands|what can you do|abi|käsud)", help_text),
]
RULES += MORE


def run_phrase(text, others):
    """The reply to an instant command, or None for the assistant. others: words that mean another computer."""
    phrase = text.lower().strip(" .!?").replace("ё", "е")
    if any(word in phrase for word in others):
        return None
    for pattern, do in RULES:
        m = re.fullmatch(pattern, phrase)
        if m:
            done = do(m)
            if done is False:      # not for this rule after all
                continue
            return done if isinstance(done, dict) else {"reply": t("Done") + (f": {done}" if isinstance(done, str) and done else "")}
    return None
