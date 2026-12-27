"""The chat must survive whatever an agent answers."""
import unittest
from unittest import mock

from longarm.assistant import chat, local
from longarm.core import config, i18n


class Answers(unittest.TestCase):
    def setUp(self):
        i18n.set_default("en")
        config.save({"id": "desktop", "name": "Desktop", "agent": "ollama"})

    def ask(self, answer):
        with mock.patch.object(chat.agents, "answer", return_value=(answer, 0)), \
             mock.patch.object(chat, "media", return_value={"title": "", "playing": False}), \
             mock.patch.object(chat, "locked", return_value=False), mock.patch.object(chat, "level", return_value=""), \
             mock.patch.object(chat.limits, "news", return_value=[]), mock.patch.object(chat, "act") as act:
            return chat.ask("please do it", "desktop"), act

    def test_broken_steps_are_reported_not_raised(self):
        reply, act = self.ask('{"reply":"ok","steps":[["action","poweroff"],{"action":"mute"},{"target":"desktop"}]}')
        self.assertIn("could not be read", reply["reply"])
        act.assert_called_once_with({"action": "mute"})
        self.assertEqual(reply["confirm"], [])

    def test_text_that_is_no_plan_is_shown_as_it_is(self):
        self.assertEqual(self.ask("Tallinn {almost")[0]["reply"], "Tallinn {almost")
        self.assertEqual(self.ask("{not json}")[0]["reply"], "{not json}")

    def test_nothing_done_is_never_called_done(self):
        self.assertEqual(self.ask('{"need":["windows"]}')[0]["reply"], "I cannot do that")

    def test_the_local_model_can_only_name_known_actions(self):
        plan = local.schema()["anyOf"][0]["properties"]["steps"]["items"]
        self.assertIn("close_window", plan["properties"]["action"]["enum"])
        self.assertEqual(len(local.schema(escalate=True)["anyOf"]), len(local.schema()["anyOf"]) + 1)


if __name__ == "__main__":
    unittest.main()
