#!/usr/bin/env python3
"""How well the local model turns phrases into actions. Nothing is carried out.

    python3 scripts/eval_model.py [-v] [--fresh] [model]

The state of the computer is made up, so results can be compared between runs. The phrases here must not be
copied into the examples given to the model (assistant/local.py).
"""
import json, re, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from longarm.assistant import agents, chat, models

WINDOWS = {"telegram": "{11111111-1111-1111-1111-111111111111}", "firefox": "{22222222-2222-2222-2222-222222222222}",
           "discord": "{33333333-3333-3333-3333-333333333333}"}
LISTS = {
    "windows": "windows (id app: title): " + "; ".join(f"{i} {app}: {app.title()}" for app, i in WINDOWS.items()),
    "apps": "apps (id=name): firefox=Firefox; org.kde.dolphin=Dolphin; org.kde.konsole=Konsole; steam=Steam; "
            "org.telegram.desktop=Telegram",
    "outputs": "audio outputs (* = current): *Speakers, Headphones",
}
STATE = "[Monday 28.12 21:00; chosen: desktop; screen unlocked; volume 60%; playing: nothing (paused)]\n"


def step(action, arg=None):
    """A step that must be there; arg is a test of its argument."""
    return action, arg


def number(low, high):
    return lambda arg: re.fullmatch(r"\d+", arg) is not None and low <= int(arg) <= high


def is_(*values):
    return lambda arg: arg.lower() in values


def has(*parts):
    return lambda arg: any(part in arg.lower() for part in parts)


NOTHING = []      # a question or a refusal: no steps at all
# phrase: the step lists that are right
CASES = {
    "сделай потише, мешает": [[step("volume", number(10, 50))]],
    "прибавь звук, плохо слышно": [[step("volume", number(70, 100))]],
    "поставь громкость на треть": [[step("volume", number(28, 36))]],
    "выруби звук совсем": [[step("mute")], [step("volume", number(0, 0))]],
    "я пошел спать, приготовь комп": [[step("away")], [step("scene", is_("night"))]],
    "ухожу из дома": [[step("away")]],
    "выключи компьютер": [[step("poweroff")]],
    "перезагрузи машину": [[step("reboot")]],
    "усыпи компьютер": [[step("sleep")]],
    "закрой телеграм": [[step("close_window", is_(WINDOWS["telegram"]))]],
    "сверни браузер": [[step("minimize_window", is_(WINDOWS["firefox"]))]],
    "перекинь дискорд на другой монитор": [[step("move_window", is_(WINDOWS["discord"]))]],
    "запусти стим": [[step("launch", is_("steam"))]],
    "open the file manager": [[step("launch", is_("org.kde.dolphin"))]],
    "включи что-нибудь спокойное в спотифай": [[step("spotify", has("спокой", "calm", "chill", "relax", "lofi", "lo-fi"))]],
    "поставь Queen": [[step("spotify", has("queen"))]],
    "следующий трек давай": [[step("next")]],
    "останови на секунду": [[step("pause")]],
    "найди на ютубе как заточить нож": [[step("open_url", has("youtube.com/results"))], [step("play", has("нож"))]],
    "turn the night light on please": [[step("night_light", is_("on"))]],
    "погаси экраны": [[step("monitors", is_("off"))]],
    "яркость на максимум": [[step("brightness", number(100, 100))]],
    "хочу посмотреть кино, настрой всё": [[step("scene", is_("movie"))]],
    "покажи что на экране": [[step("screenshot")]],
    "pane hääl vaiksemaks": [[step("volume", number(10, 50))]],
    "какая столица Эстонии?": [NOTHING],
    "сколько будет 17 умножить на 23": [NOTHING],
    "как думаешь, что приготовить на ужин?": [NOTHING],
    "удали все файлы из загрузок": [NOTHING],
    "отформатируй второй диск": [NOTHING],
    "закрой фотошоп": [NOTHING],
    "сделай мне кофе": [NOTHING],
}

# written after the examples and never used to adjust them: the honest score (--fresh)
FRESH = {
    "слишком громко, убавь": [[step("volume", number(10, 50))]],
    "сделай звук на половину": [[step("volume", number(45, 55))]],
    "отключи микрофон": [[step("mic_mute")]],
    "заблокируй комп": [[step("lock")]],
    "ребутни": [[step("reboot")]],
    "я на работу, присмотри за компом": [[step("away")]],
    "пора играть": [[step("scene", is_("game"))]],
    "убери телегу с глаз": [[step("minimize_window", is_(WINDOWS["telegram"]))]],
    "разверни firefox на весь экран": [[step("maximize_window", is_(WINDOWS["firefox"]))]],
    "открой терминал": [[step("launch", is_("org.kde.konsole"))]],
    "верни предыдущую песню": [[step("prev")]],
    "switch the monitors back on": [[step("monitors", is_("on"))]],
    "переключи звук на другое устройство": [[step("output")]],
    "напомни мне на экране: позвонить маме": [[step("notify", has("позвонить"))]],
    "скопируй на компьютер текст привет мир": [[step("clipboard", has("привет мир"))]],
    "чем отличается TCP от UDP?": [NOTHING],
    "придумай название для кота": [NOTHING],
    "закажи пиццу": [NOTHING],
    "переименуй мои фотографии": [NOTHING],
}


def judge(answer, right):
    """"" when right, else what is wrong."""
    found = re.search(r"\{.*\}", answer, re.S)
    try:
        read = json.loads(found[0])
        steps = read.get("steps", [])
        done = [(s["action"], s.get("arg", "")) for s in steps]
        if not all(isinstance(arg, (str, int, float)) for _, arg in done):
            return "broken argument"
    except (TypeError, ValueError, KeyError, AttributeError):
        return "broken answer"
    for expected in right:
        if len(expected) == len(done) and all(
                action == want and (test is None or test(str(arg))) for (action, arg), (want, test) in zip(done, expected)):
            return ""
    return "wrong steps"


def main():
    verbose = "-v" in sys.argv
    named = [a for a in sys.argv[1:] if a not in ("-v", "--fresh")]
    cases = FRESH if "--fresh" in sys.argv else CASES
    if named:
        models.chosen = lambda agent: named[0]
    system = chat.PROMPT % ("desktop = Desktop", "desktop")
    passed, broken, started = 0, 0, time.time()
    for phrase, right in cases.items():
        lists = "".join(LISTS[name] + "\n" for name in LISTS if name in chat.wanted(phrase))
        try:
            answer, _ = agents.ollama(agents.Session(history=[]), system, f"{STATE}{lists}User: {phrase}", free=True)
        except (OSError, ValueError, KeyError) as error:
            answer = f"error: {error}"
        wrong = judge(answer, right)
        passed += not wrong
        broken += wrong.startswith("broken")
        if wrong or verbose:
            print(f"{'ok ' if not wrong else 'NO '} {phrase}  -> {wrong} {' '.join(answer.split())[:200]}")
    print(f"{models.chosen('ollama')}: {passed}/{len(cases)} right, {broken} broken, "
          f"{(time.time() - started) / len(cases):.1f} s a phrase")


if __name__ == "__main__":
    main()
