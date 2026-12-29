import unittest
from unittest.mock import patch

from assistant.router import Router
from assistant.skills.timer import TimerSkill, describe, parse_seconds


class FakeTimer:
    made = []

    def __init__(self, seconds, function):
        self.seconds, self.function = seconds, function
        self.cancelled = False
        self.made.append(self)

    def start(self):
        pass

    def cancel(self):
        self.cancelled = True


class TimerTest(unittest.TestCase):
    def setUp(self):
        FakeTimer.made = []
        patcher = patch("assistant.skills.timer.threading.Timer", FakeTimer)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.skill = TimerSkill()
        self.said = []
        self.skill.announce = self.said.append

    def test_parse_seconds(self):
        cases = {
            "set a timer for five minutes": 300,
            "set a timer for twenty five minutes": 1500,
            "set a timer for 90 seconds": 90,
            "one hour and ten minutes": 4200,
            "a minute": 60,
            "set a timer": 0,
            "set a timer for twenty": 0,
        }
        for text, expected in cases.items():
            self.assertEqual(parse_seconds(text), expected, text)

    def test_describe(self):
        self.assertEqual(describe(3600), "1 hour")
        self.assertEqual(describe(90), "1 minute and 30 seconds")

    def test_timer_speaks_when_done(self):
        reply = self.skill.handle("set a timer for five minutes")
        self.assertEqual(reply, "Timer set for 5 minutes.")
        self.assertEqual(self.skill.handle("how much time is left"), "You have 5 minutes left.")
        FakeTimer.made[0].function()
        self.assertIn("Time is up. Your timer for 5 minutes is done.", self.said[0])
        self.assertEqual(self.skill.handle("how much time is left"), "There is no timer.")

    def test_cancelled_timer_stays_quiet(self):
        self.skill.handle("set a timer for one minute")
        self.assertEqual(self.skill.handle("cancel the timer"), "Timer cancelled.")
        self.assertTrue(FakeTimer.made[0].cancelled)
        FakeTimer.made[0].function()
        self.assertEqual(self.said, [])
        self.assertEqual(self.skill.handle("cancel the timer"), "There is no timer.")

    def test_router(self):
        router = Router()
        self.assertFalse(router.understands("set a timer"))
        self.assertTrue(router.understands("set a timer for ten minutes"))
        said = []
        router.set_announcer(said.append)
        for skill in router.skills:
            skill.announce("hello")
        self.assertEqual(said, ["hello"] * len(router.skills))


if __name__ == "__main__":
    unittest.main()
