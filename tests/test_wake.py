import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from assistant.main import NOT_HEARD, SAY_AGAIN, WAKE_REPLY, make_wake_reader
from assistant.router import Router
from assistant.wake import WakeWord, load_sounds, pick_sounds, save_sounds


class FakeListener:
    def __init__(self, *texts):
        self.texts = list(texts)

    def listen(self, **options):
        return self.texts.pop(0)


class FakeSpeaker:
    def __init__(self):
        self.said = []

    def say(self, text):
        self.said.append(text)


class WakeTest(unittest.TestCase):
    def setUp(self):
        self.wake = WakeWord(["a tree", "artery"])
        self.speaker = FakeSpeaker()

    def test_get_command(self):
        cases = {
            "a tree what time is it": "what time is it",
            "hey artery weather": "weather",
            "a tree": "",
            "what time is it": None,
            "i saw a tree": None,
            "a treehouse": None,
            "": None,
        }
        for text, expected in cases.items():
            self.assertEqual(self.wake.get_command(text), expected, text)

    def read(self, *texts):
        return make_wake_reader(
            FakeListener(*texts), self.wake, self.speaker, Router()
        )()

    @patch("builtins.print")
    def test_reader(self, printed):
        self.assertEqual(self.read("a tree weather"), "weather")
        self.assertEqual(self.speaker.said, [])
        self.assertEqual(self.read("a tree", "what time is it"), "what time is it")
        self.assertEqual(self.speaker.said, [WAKE_REPLY])
        # The name again, before the question or together with it.
        self.assertEqual(self.read("a tree", "a tree", "weather"), "weather")
        self.assertEqual(self.read("a tree", "a tree weather"), "weather")
        self.assertEqual(self.read("a tree", "a tree", "a tree", "a tree"), "")
        self.assertEqual(self.read("a tree", ""), "")
        self.assertEqual(self.speaker.said[-1], NOT_HEARD)
        self.assertEqual(self.read("a tree", "what is it"), "what time is it")
        # An unclear question is asked again.
        self.assertEqual(self.read("a tree", "what", "what time is it"), "what time is it")
        self.assertEqual(self.speaker.said[-1], SAY_AGAIN)
        printed.reset_mock()
        self.assertEqual(self.read("private talk"), "")
        printed.assert_not_called()

    @patch("assistant.wake.config.WAKE_WORD", "computer")
    def test_computer(self):
        wake = WakeWord()
        self.assertEqual(wake.sounds, ["computer"])
        self.assertEqual(wake.get_command("the computer"), "")
        self.assertEqual(wake.get_command("computer what time is it"), "what time is it")
        self.assertIsNone(wake.get_command("a tree"))

    def test_teach_and_load(self):
        sounds = pick_sounds(["a tree", "the", "", "artery", "a tree"])
        self.assertEqual(sounds, ["a tree", "artery"])
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "wake_words.txt"
            with (
                patch("assistant.wake.config.WAKE_WORDS_FILE", file),
                patch("assistant.wake.config.WAKE_WORD", "atri"),
            ):
                self.assertIn("a tree", load_sounds())
                save_sounds(sounds)
                self.assertEqual(load_sounds(), sounds)


if __name__ == "__main__":
    unittest.main()
