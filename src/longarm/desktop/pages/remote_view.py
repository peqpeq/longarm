"""Using another computer of the network from this one."""
import base64, json, os, subprocess, urllib.parse

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QApplication, QFileDialog, QHBoxLayout, QLineEdit, QMessageBox, QSlider, QVBoxLayout, QWidget

from longarm.core import config
from longarm.network import net
from longarm.core.i18n import t
from longarm.desktop.ui.widgets import Section, button, label
from longarm.desktop.ui.work import in_background

SIGN_KEY = config.CONFIG_DIR + "/sign.pem"


def public_key():
    """The key this computer signs with when another one asks for proof."""
    if not os.path.exists(SIGN_KEY):
        with os.fdopen(os.open(SIGN_KEY, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
            f.write(subprocess.run(["openssl", "ecparam", "-genkey", "-name", "prime256v1", "-noout"],
                                   capture_output=True, check=True).stdout)
    der = subprocess.run(["openssl", "pkey", "-in", SIGN_KEY, "-pubout", "-outform", "DER"],
                         capture_output=True, check=True).stdout
    return base64.b64encode(der).decode()


class Other:
    """Requests to one computer. Everything here blocks: call it from a thread."""

    def __init__(self, computer):
        self.id, self.address = computer["id"], computer["address"]

    def ask(self, path, body=None, raw=None, timeout=8):
        return net.call(self.address, path, body, raw, timeout)

    def status(self, path="/status", body=None):
        return json.loads(self.ask(path, body))

    def screenshot(self):
        challenge = self.status("/challenge")
        if not challenge["enrolled"]:
            self.ask("/enroll", {"key": public_key()})
        else:
            public_key()
        signature = subprocess.run(["openssl", "dgst", "-sha256", "-sign", SIGN_KEY],
                                   input=f"view|{self.id}|{challenge['nonce']}".encode(),
                                   capture_output=True, check=True).stdout
        grant = self.status("/view", {"nonce": challenge["nonce"], "sig": base64.b64encode(signature).decode()})["grant"]
        return self.ask(f"/screen?m=0&g={urllib.parse.quote(grant)}", timeout=20)


class RemoteView(QWidget):
    def __init__(self):
        super().__init__()
        self.other, self.busy = None, False
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(32, 24, 32, 24)
        self.column.setSpacing(14)
        self.title = label("", "title")
        self.state = label("", "muted")
        self.column.addWidget(self.title)
        self.column.addWidget(self.state)

        media = Section(t("Now playing"))
        self.playing = media.label("", "muted")
        media.row(button(t("Back"), lambda: self.command("/prev")), button(t("Pause"), lambda: self.command("/pause")),
                  button(t("Next"), lambda: self.command("/next")))
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.sliderReleased.connect(
            lambda: self.command("/act", {"action": "volume", "arg": self.volume.value()}))
        media.add(self.volume)
        self.column.addWidget(media)

        power = Section(t("Computer"))
        power.row(button(t("Mute"), lambda: self.command("/mute")), button(t("Lock"), lambda: self.command("/lock")),
                  button(t("Monitors off"), lambda: self.command("/monitors-off")),
                  button(t("Monitors on"), lambda: self.command("/monitors-on")),
                  button(t("Sleep"), self.sleep))
        self.column.addWidget(power)

        send = Section(t("Send"))
        line = QHBoxLayout()
        self.text = QLineEdit()
        self.text.setPlaceholderText(t("Text or link"))
        line.addWidget(self.text, 1)
        line.addWidget(button(t("Send to clipboard"), self.send_text))
        line.addWidget(button(t("Get"), self.get_text))
        send.column.addLayout(line)
        send.row(button(t("Send a file or photo"), self.send_file), button(t("Screenshot"), self.screenshot))
        self.column.addWidget(send)
        self.picture = label()
        self.picture.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.column.addWidget(self.picture)
        self.column.addStretch()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)

    def show_computer(self, computer):
        self.other = Other(computer)
        self.title.setText(computer["name"])
        self.state.setText(t("Connecting…"))
        self.playing.setText("")
        self.picture.clear()
        self.busy = False
        self.timer.start(3000)
        self.poll()

    def run(self, work, done=None):
        other = self.other

        def finished(result, error):
            if other is not self.other:
                return      # another computer was chosen meanwhile
            if error:
                self.state.setText(t("Error: {}", error))
            elif done:
                done(result)

        in_background(self, lambda: work(other), finished)

    def poll(self):
        if not self.isVisible() or self.busy:
            return
        self.busy = True

        def finished(result, error):
            self.busy = False
            if error:
                self.state.setText(t("Error: {}", error))
            else:
                self.apply(result)

        other = self.other
        in_background(self, other.status, lambda r, e: other is self.other and finished(r, e))

    def showEvent(self, event):
        super().showEvent(event)
        if self.other:
            QTimer.singleShot(0, self.poll)

    def apply(self, status):
        self.state.setText(t("locked") if status.get("locked") else
                           t("CPU {}% · RAM {}%", status.get("cpu"), status.get("mem")))
        self.playing.setText(status.get("title") or t("Nothing is playing"))
        if status.get("volume") is not None and not self.volume.isSliderDown():
            self.volume.setValue(status["volume"])

    def command(self, path, body=None):
        self.run(lambda other: other.status(path, body or {}), self.apply)

    def sleep(self):
        if QMessageBox.question(self, "longarm", t("Sleep") + " «" + self.title.text() + "»?") \
                == QMessageBox.StandardButton.Yes:
            self.run(lambda other: other.status("/sleep", {}), lambda _: self.state.setText(t("asleep")))

    def send_text(self):
        text = self.text.text()
        if text:
            self.run(lambda other: other.status("/clip", {"text": text}),
                     lambda _: self.state.setText(t("The text is in the computer's clipboard")))

    def get_text(self):
        def got(clip):
            self.text.setText(clip.get("text", ""))
            QApplication.clipboard().setText(clip.get("text", ""))

        self.run(lambda other: other.status("/clip"), got)

    def send_file(self):
        path, _ = QFileDialog.getOpenFileName(self, t("Send a file or photo"))
        if not path:
            return

        def upload(other):
            with open(path, "rb") as f:
                return other.ask("/upload?name=" + urllib.parse.quote(os.path.basename(path)), raw=f, timeout=600)

        self.state.setText(t("Sending…"))
        self.run(upload, lambda _: self.state.setText(t("Done")))

    def screenshot(self):
        def show(data):
            picture = QPixmap()
            picture.loadFromData(data)
            self.picture.setPixmap(picture.scaledToWidth(max(self.width() - 80, 200),
                                                         Qt.TransformationMode.SmoothTransformation))

        self.run(Other.screenshot, show)
