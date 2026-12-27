"""The free commands: which phrase does what, without touching the computer."""
import re, unittest
from unittest import mock

from longarm.assistant.commands import rules, timers
from longarm.core import config, i18n


def rule(phrase):
    """The function of the first rule that matches."""
    return next((do.__name__ for pattern, do in rules.RULES if re.fullmatch(pattern, phrase)), None)


class Commands(unittest.TestCase):
    def setUp(self):
        i18n.set_default("en")
        config.save({"id": "desktop", "name": "Desktop"})

    def test_phrases_reach_the_right_handler(self):
        for phrase, handler in {"найди файл отчет": "find_files", "открой 2": "open_found", "отправь 2 на телефон": "send_found",
                                "выключи комп через 40 минут": "off_later", "выключи мониторы через 5 минут": "then_in",
                                "list open windows": "tell_windows", "статус": "tell_status"}.items():
            with self.subTest(phrase):
                self.assertEqual(rule(phrase), handler)

    def test_shutting_down_later_asks_first(self):
        answer = rules.run_phrase("shut down in 2 hours", [])
        self.assertEqual(answer["confirm"], [{"target": "desktop", "action": "off-in:120"}])

    def test_power_off_is_never_put_on_a_plain_timer(self):
        with mock.patch.object(timers, "later") as later:
            rules.run_phrase("in 5 minutes sleep", [])
        later.assert_not_called()

    def test_questions_are_left_to_the_assistant(self):
        for phrase in ("переведи привет", "который час", "what is the weather"):
            self.assertIsNone(rules.run_phrase(phrase, []), phrase)

    def test_phrases_about_another_computer_are_left_to_the_assistant(self):
        self.assertIsNone(rules.run_phrase("пауза на ноутбуке", ["ноут"]))


if __name__ == "__main__":
    unittest.main()
