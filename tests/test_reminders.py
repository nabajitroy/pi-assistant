import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from assistant.router import Router
from assistant.skills.reminders import ReminderSkill, parse_task, parse_when

NOW = datetime(2027, 1, 5, 15, 20, 30)  # A Tuesday, 3:20 PM.


class ReminderTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "reminders.json"
        self.now = NOW
        self.said = []
        self.skill = self.new_skill()

    def new_skill(self):
        skill = ReminderSkill(self.file, now=lambda: self.now)
        skill.announce = self.said.append
        return skill

    def test_parse_when(self):
        cases = {
            "in ten minutes": "5 15:30",
            "in one hour and five minutes": "5 16:25",
            "at eight": "5 20:00",
            "at two": "6 02:00",
            "at three thirty": "5 15:30",
            "at eight in the morning": "6 08:00",
            "at eight in the evening": "5 20:00",
            "at seven forty five p m": "5 19:45",
            "at 7:45 pm": "5 19:45",
            "at 18:05": "5 18:05",
            "at twelve in the afternoon": "6 12:00",
            "at ten at night": "5 22:00",
            "at two at night": "6 02:00",
            "at noon": "6 12:00",
            "at midnight": "6 00:00",
            "tonight at nine": "5 21:00",
            "tomorrow at eight": "6 08:00",
            "tomorrow at four": "6 16:00",
            "tomorrow at six a m": "6 06:00",
            "at 25": None,
            "in the morning": None,
            "in minutes": None,
            "": None,
        }
        for text, expected in cases.items():
            when = parse_when(f"remind me to rest {text}", NOW)
            found = when and f"{when.day} {when:%H:%M}"
            self.assertEqual(found, expected, text)

    def test_parse_task(self):
        cases = {
            "remind me to drink water in ten minutes": "drink water",
            "remind me in ten minutes to drink water": "drink water",
            "please remind me to call my mother tomorrow at eight p m": "call my mother",
            "remind me to rest in half an hour": "rest",
            "remind me to eat at noon, please": "eat",
            "remind me at seven": "",
        }
        for text, expected in cases.items():
            self.assertEqual(parse_task(text), expected, text)

    def test_reminds_once(self):
        reply = self.skill.handle("remind me to take my medicine in ten minutes")
        self.assertEqual(reply, "Okay. I will remind you to take your medicine in 10 minutes.")
        self.skill.check()
        self.assertEqual(self.said, [])
        self.now += timedelta(minutes=10)
        self.skill.check()
        self.skill.check()
        message = "This is your reminder to take your medicine."
        self.assertEqual(self.said, [f"{message} {message}"])

    def test_restart_keeps_reminders(self):
        self.skill.handle("remind me at four")
        self.skill.handle("remind me to drink water at five")
        self.now = NOW + timedelta(hours=1)
        skill = self.new_skill()
        skill.check()
        self.assertEqual(self.said, ["You missed a reminder, at 4:00 PM."])
        self.assertEqual(
            skill.handle("what are my reminders"),
            "You have 1 reminder. Drink water, at 5:00 PM.",
        )

    def test_list_and_cancel(self):
        self.assertEqual(self.skill.handle("what are my reminders"), "You have no reminders.")
        self.assertEqual(self.skill.handle("cancel my reminders"), "You have no reminders.")
        reply = self.skill.handle("remind me to call my mother at eight in the morning")
        self.assertEqual(reply, "Okay. I will remind you to call your mother tomorrow at 8:00 AM.")
        self.skill.handle("remind me in half an hour")
        self.assertEqual(
            self.skill.handle("what are my reminders"),
            "You have 2 reminders. Reminder, at 3:50 PM. Call your mother, tomorrow at 8:00 AM.",
        )
        self.assertEqual(self.skill.handle("cancel my reminders"), "All reminders cancelled.")
        self.assertEqual(self.new_skill().handle("what are my reminders"), "You have no reminders.")

    def test_unclear_words_never_cancel(self):
        router = Router([self.skill])
        self.skill.handle("remind me at five")
        for heard in ("for my reminders", "my reminders", "all reminders", "are my reminders"):
            self.assertIn("You have 1", router.reply(router.guess(heard)), heard)
        self.assertEqual(router.reply("cancel all reminders"), "Reminder cancelled.")

    def test_broken_file(self):
        self.file.write_text("{not json")
        with self.assertLogs("assistant.skills.reminders", "ERROR"):
            self.assertEqual(self.new_skill().handle("what are my reminders"), "You have no reminders.")

    def test_no_time(self):
        self.assertIn("When?", self.skill.handle("remind me to drink water"))
        self.assertFalse(self.file.exists())

    def test_router(self):
        router = Router()
        self.assertIsInstance(router.skills[0], ReminderSkill)
        self.assertFalse(router.understands("remind me to drink water"))
        self.assertTrue(router.understands("remind me to drink water in ten minutes"))
        self.assertTrue(router.understands("what are my reminders"))
        self.assertFalse(router.skills[0].matches("cancel the timer"))
        self.assertIn("in ten minutes", router.parts())
        self.assertNotIn("in ten minutes", router.phrases())


if __name__ == "__main__":
    unittest.main()
