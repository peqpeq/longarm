"""Run something slow in a thread and hand the result back to the window."""
import threading
import urllib.error, json

from PyQt6.QtCore import QObject, pyqtSignal


class Job(QObject):
    finished = pyqtSignal(object, str)


def explain(error):
    if isinstance(error, urllib.error.HTTPError):
        try:
            return json.loads(error.read())["error"]
        except (ValueError, KeyError):
            return str(error)
    return str(getattr(error, "reason", error))


def in_background(owner, work, done):
    """done(result, error text) is called on the window's thread; owner keeps the job alive."""
    job = Job(owner)
    job.finished.connect(done)
    job.finished.connect(job.deleteLater)

    def run():
        try:
            result, error = work(), ""
        except Exception as e:
            result, error = None, explain(e)
        try:
            job.finished.emit(result, error)
        except RuntimeError:
            pass      # the window is gone

    threading.Thread(target=run, daemon=True).start()
