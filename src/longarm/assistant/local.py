"""What only the small local model needs: a fixed shape for its answer and examples to follow."""
from longarm.system.actions import PLAIN, WITH_ARGUMENT

ACTIONS = sorted({*PLAIN, *WITH_ARGUMENT, "play", "scene", "screenshot", "unlock", "focus_window", "close_window",
                  "minimize_window", "maximize_window", "move_window"})

EXAMPLES = """
Examples (the computer's state is left out here):
User: убавь немного -> (volume 60%) {"reply":"Сделал тише.","steps":[{"action":"volume","arg":"40"}]}
User: музыку в спотифае погромче -> {"reply":"Прибавил в Spotify.","steps":[{"action":"music_volume","arg":"80"}]}
User: я отойду ненадолго -> {"reply":"Блокирую и гашу мониторы.","steps":[{"action":"away","arg":""}]}
User: спокойной ночи -> {"reply":"Доброй ночи.","steps":[{"action":"scene","arg":"night"}]}
User: вырубай комп -> {"reply":"Подтверди выключение на телефоне.","steps":[{"action":"poweroff","arg":""}]}
User: отправь в сон -> {"reply":"Подтверди сон на телефоне.","steps":[{"action":"sleep","arg":""}]}
User: убери с экрана блокнот -> (windows (id app: title): {aaaa} kate: notes) {"reply":"Свернул.","steps":[{"action":"minimize_window","arg":"{aaaa}"}]}
User: open the calculator -> (apps (id=name): org.kde.kcalc=Calculator) {"reply":"Opening it.","steps":[{"action":"launch","arg":"org.kde.kcalc"}]}
User: давай что-то бодрое -> {"reply":"Включаю бодрое.","steps":[{"action":"spotify","arg":"energetic upbeat mix"}]}
User: дальше -> {"reply":"Следующий.","steps":[{"action":"next","arg":""}]}
User: почему небо голубое? -> {"reply":"Воздух рассеивает синий свет сильнее остальных цветов.","steps":[]}
User: почисти папку с музыкой -> {"reply":"Удалять файлы я не могу.","steps":[]}
User: запусти программу, которой нет в списке -> {"reply":"Такой программы на компьютере нет.","steps":[]}

Rules: "arg" is always a string, "" when the action needs none. A window id is copied exactly, braces included; launch takes the
id from the apps list, not the name. Loudness is "volume"; "music_volume" only when Spotify is named. A question or a wish no
action covers gets "steps":[] and no link."""


def _shape(required, **properties):
    return {"type": "object", "properties": properties, "required": required, "additionalProperties": False}


def schema(escalate=False):
    """The answers the model can give at all: a plan, a request for a list, or passing the phrase on."""
    step = _shape(["action", "arg"], action={"type": "string", "enum": ACTIONS}, arg={"type": "string"},
                  target={"type": "string"}, n={"type": "integer"})
    shapes = [_shape(["reply", "steps"], reply={"type": "string"}, steps={"type": "array", "items": step, "maxItems": 8}),
              _shape(["need"], need={"type": "array", "items": {"type": "string", "enum": ["apps", "windows", "outputs"]},
                                     "minItems": 1})]
    if escalate:
        shapes.append(_shape(["escalate"], escalate={"type": "boolean"}))
    return {"anyOf": shapes}
