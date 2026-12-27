"""Where the files of the project are: the same in a clone and in the installed package."""
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
ROOT = PACKAGE.parents[1]
HELPERS = PACKAGE / "helpers"
LANG = ROOT / "lang"
ART = ROOT / "art"
FONTS = ROOT / "app/src/main/res/font"
WORDMARK = ROOT / "app/src/main/res/drawable-nodpi/wordmark.png"


def helper(name):
    """The script of a helper process."""
    return str(HELPERS / f"{name}.py")
