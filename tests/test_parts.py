"""File search, finding the phone, the shutdown timer, the touchpad commands."""
import os, tempfile, time, unittest
from unittest import mock

from longarm.core import config
from longarm.sharing import finder
from longarm.system import offtimer, pad, ring, windows


class Finder(unittest.TestCase):
    def test_search_by_name_and_kind_skips_hidden_folders(self):
        config.save({"id": "desktop"})
        with tempfile.TemporaryDirectory() as home:
            for name in ("Docs/Отчёт.pdf", "Docs/cat.jpg", ".ssh/отчет_key"):
                os.makedirs(os.path.dirname(f"{home}/{name}"), exist_ok=True)
                open(f"{home}/{name}", "w").close()
            with mock.patch.object(finder, "HOME", home):
                self.assertEqual([f["name"] for f in finder.search("отчет")], ["Отчёт.pdf"])
                self.assertEqual([f["name"] for f in finder.search("photo today")], ["cat.jpg"])
                self.assertEqual(finder.search(""), [])


class Icons(unittest.TestCase):
    def test_launchers_named_differently_from_the_window(self):
        with tempfile.TemporaryDirectory() as folder:
            for name, text in {"idea-1234": "Name=IntelliJ IDEA\nIcon=idea\nStartupWMClass=jetbrains-idea",
                               "Dota 2": "Name=Dota 2\nIcon=steam_icon_570"}.items():
                with open(f"{folder}/{name}.desktop", "w") as f:
                    f.write("[Desktop Entry]\n" + text + "\n")
            with mock.patch.object(windows, "APPLICATIONS", (folder,)):
                self.assertEqual(windows.icon_name("", "jetbrains-idea"), "idea")
                self.assertEqual(windows.icon_name("", "dota2"), "steam_icon_570")
                self.assertEqual(windows.icon_name("", "Unknown"), "unknown")


class Ring(unittest.TestCase):
    def test_a_call_and_its_stop_reach_the_waiting_phone(self):
        with mock.patch.object(ring, "HOLD", 0):
            ring.call("p")
            called = ring.wait("p", 0)["ring"]
            time.sleep(0.05)
            ring.stop("p")
            stopped = ring.wait("p", called)["stop"]
            self.assertEqual(ring.wait("p", stopped), {})
        self.assertTrue(ring.listening("p"))


class OffTimer(unittest.TestCase):
    def test_timer_is_set_and_taken_back(self):
        config.save({"id": "desktop"})
        with mock.patch.object(offtimer, "run", return_value="active") as run:
            offtimer.start(40)
            self.assertAlmostEqual(offtimer.left(), 40 * 60, delta=5)
            self.assertTrue(offtimer.cancel())
            self.assertEqual(offtimer.left(), 0)
        self.assertIn("poweroff", [word for call in run.call_args_list for word in call.args])

    def test_only_sensible_delays(self):
        self.assertRaises(ValueError, offtimer.start, 0)
        self.assertRaises(ValueError, offtimer.start, 100_000)


class Pad(unittest.TestCase):
    def test_a_command_starts_the_helper_once_and_reaches_it(self):
        with mock.patch.object(pad.subprocess, "Popen") as start, mock.patch.object(pad.threading, "Thread"), \
             mock.patch.object(pad, "running", None):
            start.return_value.poll.return_value = None
            self.assertTrue(pad.send("click"))
            self.assertTrue(pad.send("rel 1 2"))
        start.assert_called_once()
        self.assertTrue(start.call_args.args[0][1].endswith("helpers/pointer.py"))
        start.return_value.stdin.write.assert_called_with(b"rel 1 2\n")

    def test_only_known_commands(self):
        for good in ("rel 3.5 -2.0", "click", "scroll -4", "key arrowup", "type 61.44f"):
            self.assertTrue(pad.COMMAND.fullmatch(good), good)
        for bad in ("rel 1; rm", "key f4", "click 0 0", "type zz"):
            self.assertFalse(pad.COMMAND.fullmatch(bad), bad)


if __name__ == "__main__":
    unittest.main()
