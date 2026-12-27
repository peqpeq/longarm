"""The program stays in the tray when its window is closed, and only one of it runs."""
import os

from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import QMenu, QSystemTrayIcon

from longarm.core.i18n import t

NAME = f"longarm-{os.getuid()}"


def already_running():
    """Ask the running program to show its window."""
    other = QLocalSocket()
    other.connectToServer(NAME)
    return other.waitForConnected(300)


def show(window):
    window.showNormal()
    window.raise_()
    window.activateWindow()
    window.refresh()


def install(app, window):
    server = QLocalServer(app)
    QLocalServer.removeServer(NAME)       # left over by a program that was killed
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
    server.listen(NAME)
    server.newConnection.connect(lambda: (server.nextPendingConnection(), show(window)))
    if not QSystemTrayIcon.isSystemTrayAvailable():      # without a tray, closing the window has to quit
        return
    app.setQuitOnLastWindowClosed(False)
    icon = QSystemTrayIcon(app.windowIcon(), app)
    icon.setToolTip("longarm")
    menu = QMenu(window)
    menu.addAction(t("Open longarm"), lambda: show(window))
    menu.addAction(t("Quit"), app.quit)
    icon.setContextMenu(menu)
    icon.activated.connect(lambda reason: show(window) if reason == QSystemTrayIcon.ActivationReason.Trigger else None)
    icon.show()
