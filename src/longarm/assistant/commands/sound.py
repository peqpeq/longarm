"""Volume and where the sound goes."""
import re

from longarm.assistant.commands.basics import said
from longarm.core.i18n import t
from longarm.core.shell import run
from longarm.system.audio import sinks, volume


def louder(sign):
    return lambda m: volume(f"{min(int(m[1]), 100)}%{sign}")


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
