#!/usr/bin/env python3
"""Screen as H.264 on stdout: video.py MONITOR WIDTH FPS KBIT (monitor 0 is both, 1 left, 2 right).

stdin takes "view N", "sound 0|1" and input: click|right|down|drag|up|move X Y (frame fractions),
scroll X Y STEPS, key enter|backspace|esc|paste, type HEX.HEX.
Output: b"H264", width, height (2 bytes each), then frames: length (4 bytes) and data.
The high bit of the length marks an AAC audio frame.
"""
import collections, os, signal, struct, subprocess, sys, threading
from pathlib import Path

import gi
gi.require_version("Gst", "1.0")
from gi.repository import GLib, Gst

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))      # run as a script, outside the package

from portal import DesktopSession
from longarm.system.screen import outputs

INPUT_WORDS = ("click", "right", "down", "drag", "up", "move", "scroll", "key", "type")


def even(value):
    return int(value) // 2 * 2


class Layout:
    """Where every monitor sits inside the 16:9 frame, and the way back from the frame to the desktop."""

    def __init__(self, monitors, streams, width):
        self.monitors = [tuple(round(v) for v in box) for box in monitors]
        left, top = min(b[0] for b in self.monitors), min(b[1] for b in self.monitors)
        right, bottom = max(b[0] + b[2] for b in self.monitors), max(b[1] + b[3] for b in self.monitors)
        self.whole = (left, top, right - left, bottom - top)
        if len(streams) == 1 and len(self.monitors) > 1:      # KDE shares the whole desktop as one stream
            self.boxes = [self.whole]
        else:
            self.boxes = [(*props.get("position", (0, 0)), *props["size"]) for _, props in streams]
        self.nodes = [node for node, _ in streams]
        self.width, self.height = even(width), even(width * 9 / 16)
        self.show(0)

    def show(self, monitor):
        x, y, w, h = self.monitors[monitor - 1] if 0 < monitor <= len(self.monitors) else self.whole
        self.scale = min(self.width / w, self.height / h)
        self.view = (x, y, w, h)
        self.offset = ((self.width - w * self.scale) / 2, (self.height - h * self.scale) / 2)

    def pads(self):
        """Position of each captured stream inside the frame."""
        x, y = self.view[:2]
        for bx, by, bw, bh in self.boxes:
            yield {"xpos": round(self.offset[0] + (bx - x) * self.scale),
                   "ypos": round(self.offset[1] + (by - y) * self.scale),
                   "width": round(bw * self.scale), "height": round(bh * self.scale)}

    def locate(self, fx, fy):
        """Frame fraction -> (stream node, x, y) inside that stream, or None."""
        x, y, w, h = self.view
        px = x + min(max((fx * self.width - self.offset[0]) / self.scale, 0), w - 1)
        py = y + min(max((fy * self.height - self.offset[1]) / self.scale, 0), h - 1)
        for node, (bx, by, bw, bh) in zip(self.nodes, self.boxes):
            if bx <= px < bx + bw and by <= py < by + bh:
                return node, float(px - bx), float(py - by)
        return None


class Output:
    """Queue of encoded frames written to stdout; drops the backlog and lowers the bitrate when the link lags."""

    def __init__(self, encoder, fps, kbit):
        self.encoder, self.fps, self.target, self.kbit = encoder, fps, kbit, kbit
        self.queue, self.ready = collections.deque(), threading.Condition()
        self.resync, self.calm = False, 0

    def _bitrate(self, kbit):
        self.kbit, self.calm = kbit, 0
        self.encoder.set_property("bitrate", kbit)

    def video(self, sink):
        buf = sink.emit("pull-sample").get_buffer()
        keyframe = not buf.has_flags(Gst.BufferFlags.DELTA_UNIT)
        with self.ready:
            if sum(not audio for audio, _ in self.queue) > self.fps // 2:
                self.queue.clear()
                self.resync = True
                self._bitrate(max(300, self.kbit * 7 // 10))
            if self.resync and not keyframe:
                return Gst.FlowReturn.OK
            self.resync = False
            self.calm += 1
            if self.calm > self.fps * 8 and self.kbit < self.target:
                self._bitrate(min(self.target, self.kbit * 5 // 4))
            self.queue.append((False, buf.extract_dup(0, buf.get_size())))
            self.ready.notify()
        return Gst.FlowReturn.OK

    def audio(self, frame):
        with self.ready:
            if sum(audio for audio, _ in self.queue) < 25:
                self.queue.append((True, frame))
                self.ready.notify()

    def write_forever(self, width, height):
        os.write(1, b"H264" + struct.pack(">HH", width, height))
        while True:
            with self.ready:
                while not self.queue:
                    self.ready.wait()
                audio, frame = self.queue.popleft()
            data = memoryview(struct.pack(">I", len(frame) | (audio << 31)) + frame)
            while data:
                data = data[os.write(1, data):]


class Sound:
    """System sound as AAC ADTS frames, captured by ffmpeg only while switched on."""

    def __init__(self, output):
        self.output, self.process = output, None

    def switch(self, on):
        if on and not self.process:
            self.process = subprocess.Popen(
                ["ffmpeg", "-v", "error", "-f", "pulse", "-fragment_size", "3840", "-i", "@DEFAULT_MONITOR@",
                 "-ac", "2", "-ar", "48000", "-c:a", "aac", "-b:a", "96k", "-flush_packets", "1", "-f", "adts", "-"],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE)
            threading.Thread(target=self._read, args=(self.process,), daemon=True).start()
        elif not on and self.process:
            self.process.kill()
            self.process.wait()
            self.process = None

    def _read(self, ffmpeg):
        while head := ffmpeg.stdout.read(7):
            if len(head) < 7 or head[0] != 0xFF:
                break
            size = ((head[3] & 3) << 11) | (head[4] << 3) | (head[5] >> 5)
            self.output.audio(head + ffmpeg.stdout.read(size - 7))


class Streamer:
    def __init__(self, monitor, width, fps, kbit):
        self.session = DesktopSession()
        self.layout = Layout(outputs(), self.session.streams, width)
        self.pipeline = self._pipeline(fps, kbit)
        self.output = Output(self.pipeline.get_by_name("enc"), fps, kbit)
        self.sound = Sound(self.output)
        self.view(monitor)

    def _pipeline(self, fps, kbit):
        sources = [f"pipewiresrc fd={self.session.pipewire_fd()} path={node} do-timestamp=true keepalive-time=100 ! "
                   f"videorate drop-only=true max-rate={fps} ! videoconvert ! "
                   f"queue leaky=downstream max-size-buffers=1 ! mix.sink_{i}"
                   for i, node in enumerate(self.layout.nodes)]
        return Gst.parse_launch(
            " ".join(sources) + " compositor name=mix background=black ! "
            f"video/x-raw,width={self.layout.width},height={self.layout.height},framerate={fps}/1 ! "
            "videoconvert ! video/x-raw,format=NV12 ! "
            f"nvh264enc name=enc bitrate={kbit} rc-mode=cbr zerolatency=true bframes=0 tune=ultra-low-latency "
            f"gop-size={fps * 2} ! video/x-h264,profile=main ! h264parse config-interval=-1 ! "
            "video/x-h264,stream-format=byte-stream,alignment=au ! appsink name=out emit-signals=true sync=false")

    def view(self, monitor):
        """Switch monitors on the fly: the picture moves inside an unchanged frame."""
        self.layout.show(monitor)
        mixer = self.pipeline.get_by_name("mix")
        for i, position in enumerate(self.layout.pads()):
            pad = mixer.get_static_pad(f"sink_{i}")
            for name, value in position.items():
                pad.set_property(name, value)

    def input(self, words):
        word, args = words[0], words[1:]
        try:
            if word == "type":
                self.session.type_text("".join(chr(int(code, 16)) for code in args[0].split(".")))
                return
            if word == "key":
                self.session.press(args[0])
                return
            target = self.layout.locate(float(args[0]), float(args[1]))
            if not target:
                return
            self.session.move(*target)
            if word in ("click", "right"):
                button = "left" if word == "click" else "right"
                self.session.button(button, True)
                self.session.button(button, False)
            elif word in ("down", "up"):
                self.session.button("left", word == "down")
            elif word == "scroll":
                self.session.scroll(int(args[2]))
        except (KeyError, IndexError, ValueError, GLib.Error) as error:
            print("input:", words, error, file=sys.stderr)

    def command(self, words):
        if words[0] in INPUT_WORDS:
            self.input(words)
        elif len(words) == 2 and words[1].isdigit():
            if words[0] == "view":
                self.view(int(words[1]))
            elif words[0] == "sound":
                self.sound.switch(int(words[1]))
        return False

    def stop(self, code=0):
        self.sound.switch(False)
        os._exit(code)

    def _listen(self):
        for line in sys.stdin:
            if words := line.split():
                GLib.idle_add(self.command, words)
        self.stop()

    def _write(self):
        try:
            self.output.write_forever(self.layout.width, self.layout.height)
        except OSError:        # the phone disconnected
            self.stop()

    def _message(self, _, message):
        if message.type == Gst.MessageType.ERROR:
            print(message.parse_error(), file=sys.stderr)
            self.stop(1)
        elif message.type == Gst.MessageType.EOS:
            print("end of stream", file=sys.stderr)
            self.stop(1)

    def run(self):
        self.pipeline.get_by_name("out").connect("new-sample", self.output.video)
        bus = self.pipeline.get_bus()
        bus.add_signal_watch()
        bus.connect("message", self._message)
        signal.signal(signal.SIGTERM, lambda *_: self.stop())
        GLib.unix_signal_add(GLib.PRIORITY_HIGH, signal.SIGTERM, self.stop)
        threading.Thread(target=self._write, daemon=True).start()
        threading.Thread(target=self._listen, daemon=True).start()
        self.pipeline.set_state(Gst.State.PLAYING)
        GLib.MainLoop().run()


if __name__ == "__main__":
    Gst.init(None)
    Streamer(*(int(a) for a in sys.argv[1:5])).run()
