"""Settings: what each scene does."""
from PyQt6.QtWidgets import QComboBox, QVBoxLayout

from longarm.core import config
from longarm.system import audio, scenes, windows
from longarm.core.i18n import t
from longarm.desktop.ui.widgets import Section, Switch, clear, label
from longarm.desktop.ui.work import in_background

MONITORS = [("keep", "As they are"), ("all", "All on"), ("right", "Only the right one"), ("left", "Only the left one"),
            ("off", "Screens off")]
NIGHT = [("keep", "As it is"), ("on", "On"), ("off", "Off")]


class Scenes(Section):
    def __init__(self):
        super().__init__(t("Scenes"))
        self.names = list(scenes.NAMES)
        chooser = self.add(QComboBox())
        chooser.addItems([t(scenes.NAMES[name]) for name in self.names])
        chooser.activated.connect(lambda n: self.show_scene(self.names[n]))
        self.fields = QVBoxLayout()
        self.fields.setSpacing(8)
        self.column.addLayout(self.fields)
        self.buttons((t("Try it now"), self.try_it))
        self.result = self.label("", "muted")
        self.show_scene(self.names[0])

    def show_scene(self, name):
        self.name = name
        values = scenes.scene(name)
        clear(self.fields)
        self.result.setText("")
        try:
            outputs = [(n, n) for _, n, _ in audio.sinks()]
            apps = sorted(windows.apps().items(), key=lambda a: a[1].lower())
        except Exception:
            outputs, apps = [], []
        keep = ("", t("As it is"))
        self.choice(t("Monitors"), "monitors", [(k, t(v)) for k, v in MONITORS], values)
        self.choice(t("Night light"), "night_light", [(k, t(v)) for k, v in NIGHT], values)
        self.choice(t("Sound goes to"), "output", [keep, *outputs], values)
        self.choice(t("Volume"), "volume", [keep, *((str(n), f"{n}%") for n in range(10, 101, 10))], values)
        self.choice(t("Start an app"), "app", [("", t("None")), *apps], values)
        for key, text in (("pause", t("Pause what is playing")), ("lock", t("Lock the screen"))):
            self.fields.addWidget(Switch(text, values[key], lambda on, key=key: self.save(key, on)))

    def choice(self, caption, key, items, values):
        self.fields.addWidget(label(caption, "muted"))
        box = QComboBox()
        keys = [k for k, _ in items]
        current = str(values[key])
        if current and current not in keys:      # an app given by a part of its name, or a device that is away
            found = next((k for k in keys if current.lower() in k.lower() and k), current)
            if found not in keys:
                items, keys = [*items, (found, found)], [*keys, found]
            current = found
        box.addItems([text for _, text in items])
        box.setCurrentIndex(keys.index(current) if current in keys else 0)
        box.activated.connect(lambda n: self.save(key, keys[n]))
        self.fields.addWidget(box)

    def save(self, key, value):
        values = config.settings()
        values["scenes"].setdefault(self.name, {})[key] = value
        config.save(values)

    def try_it(self):
        self.result.setText("…")
        in_background(self, lambda: scenes.play(self.name),
                      lambda _, error: self.result.setText(error or t("Done")))
