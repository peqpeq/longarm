"""Start of the desktop app."""
import os, sys

from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QFont, QFontDatabase, QIcon
from PyQt6.QtWidgets import QApplication

from longarm.core import config, i18n
from longarm.core.i18n import t
from longarm.desktop import host
from longarm.desktop.drawers import tailscale
from longarm.desktop.ui import tray
from longarm.desktop.ui.widgets import STYLE, Weights
from longarm.desktop.window import Window
from longarm.network import net
from longarm.paths import ART, FONTS
from longarm.sharing import outbox


def send_to_phone(paths):
    """longarm --send FILE...: offer files to the phone, used by the file manager's menu."""
    i18n.set_default(config.settings()["language"])
    added = outbox.add(paths)
    host.run("notify-send", "--", "longarm",
               t("Open the “Share” tab on the phone to take the files ({})", added) if added else t("Only files can be sent"))


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--send":
        return send_to_phone(sys.argv[2:])
    app = QApplication(sys.argv)
    app.setApplicationName("longarm")
    app.setDesktopFileName("longarm")
    app.setWindowIcon(QIcon(str(ART / "icon.svg")))
    # Space Grotesk is the typeface of the logo; Onest steps in for Cyrillic
    for name in ("space_grotesk", "onest"):
        QFontDatabase.addApplicationFont(str(FONTS / f"{name}.ttf"))
    font = QFont()
    font.setFamilies(["Space Grotesk", "Onest"])
    app.setFont(font)
    weights = Weights(app)
    app.installEventFilter(weights)
    app.setStyleSheet(STYLE)
    i18n.set_default(os.environ.get("LONGARM_LANGUAGE") or config.settings()["language"])
    shot = sys.argv[1] == "--screenshot" if len(sys.argv) > 2 else False     # used for the README
    if not shot:
        if tray.already_running():
            return
        host.first_run()
        net.ensure_self()
    window = Window()
    window.show()
    if not shot:
        tray.install(app, window)
    if not shot and tailscale.state() != "ready":      # nothing works without it, so say it first
        QTimer.singleShot(400, window.tailscale.open)
    if shot:
        def capture():
            if os.environ.get("LONGARM_SHOT_DRAWER"):
                window.add_phone.open()
                QTimer.singleShot(600, lambda: (window.grab().save(sys.argv[2]), app.quit()))
                return
            for n, path in enumerate(sys.argv[2:4]):
                window.open(n)
                window.resize(1040, max(window.stack.currentWidget().widget().sizeHint().height() + 4, 720))
                app.processEvents()
                window.grab().save(path)
            app.quit()
        QTimer.singleShot(800, capture)
    app.exec()
