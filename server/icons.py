#!/usr/bin/env python3
"""Application icons as base64 PNG: icons.py name... -> JSON {name: base64}."""
import base64, json, os, sys
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PyQt6.QtCore import QBuffer, QIODevice
from PyQt6.QtGui import QGuiApplication, QIcon

app = QGuiApplication([])
QIcon.setThemeSearchPaths([str(Path.home() / ".local/share/icons"), "/usr/share/icons"])
QIcon.setThemeName("breeze-dark")
QIcon.setFallbackThemeName("hicolor")
out = {}
for name in sys.argv[1:]:
    icon = QIcon(name) if name.startswith("/") else QIcon.fromTheme(name)
    pix = icon.pixmap(96, 96)
    if pix.isNull():
        continue
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    pix.save(buf, "PNG")
    out[name] = base64.b64encode(bytes(buf.data())).decode()
print(json.dumps(out))
