import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from assistant.main import NOT_HEARD, SAY_AGAIN, make_stoppable_say, make_wake_reader
from assistant.router import Router
from assistant.wake import DEFAULT_SOUNDS, WakeWord, load_sounds, pick_sounds, save_sounds


# Tests must not press buttons on a real phone.
no_phone = patch("assistant.music.phone.get_objects", return_value={})
setUpModule = no_phone.start
tearDownModule = no_phone.stop


class FakeListener:
    def __init__(self, *texts):
        self.texts = list(texts)

    def listen(self, **options):
        self.options = options
        return self.texts.pop(0)


class FakeSpeaker:
    def __init__(self):
        self.said = []

    def say(self, text):
        self.said.append(text)

    def stop(self):
        return False


class LongSpeaker:
    """Talks until stop() is called, or for a short time."""

    def __init__(self):
        self.stopped = threading.Event()
        self.calls = []

    def say(self, text):
        self.stopped.wait(0.5)

    def stop(self):
        self.calls.append("stop")
        self.stopped.set()
        return True

    def pause(self):
        self.calls.append("pause")

    def resume(self):
        self.calls.append("resume")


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

    def test_many_ways_to_say_atri(self):
        wake = WakeWord(DEFAULT_SOUNDS)
        for name in ["a tree", "ah three", "hey artery", "oh tree", "tree"]:
            self.assertEqual(wake.get_command(f"{name} weather"), "weather", name)
        for text in ["all tree need water", "we meet at three", "i saw a tree"]:
            self.assertIsNone(wake.get_command(text), text)

    def test_remove_name(self):
        for name in ["Atri", "Hey Attry", "Ah-tri", "A tree", "Atri, Atri"]:
            self.assertEqual(self.wake.remove_name(f"{name}, who is he?"), "who is he?")
        self.assertEqual(
            self.wake.remove_name("Atri, a trip to Delhi"), "a trip to Delhi"
        )

    def test_add_name(self):
        self.assertEqual(
            WakeWord(["computer"]).add_name(["weather"]),
            ["weather", "computer", "hey computer", "computer weather"],
        )

    def read(self, *texts):
        return make_wake_reader(
            FakeListener(*texts), self.wake, self.speaker, Router()
        )()

    @patch("builtins.print")
    def test_reader(self, printed):
        # A clear question is returned at once. The Pi says nothing first.
        self.assertEqual(self.read("a tree weather"), "weather")
        self.assertEqual(self.read("a tree a tree weather"), "weather")
        self.assertEqual(self.read("a tree what is it"), "what time is it")
        # Only the name: stay quiet.
        self.assertEqual(self.read("a tree"), "")
        self.assertEqual(self.speaker.said, [])

        # An unclear question is asked again.
        self.assertEqual(self.read("a tree what", "what time is it"), "what time is it")
        self.assertEqual(self.speaker.said, [SAY_AGAIN])
        self.assertEqual(self.read("a tree what", "a tree", "weather"), "weather")
        self.assertEqual(self.read("a tree what", ""), "")
        self.assertEqual(self.speaker.said[-1], NOT_HEARD)

        printed.reset_mock()
        self.assertEqual(self.read("private talk"), "")
        printed.assert_not_called()

    @patch("builtins.print")
    def test_waits_for_the_question_after_the_name(self, _):
        listener = FakeListener("a tree weather")
        make_wake_reader(listener, self.wake, self.speaker, Router())()
        is_complete = listener.options["is_complete"]
        self.assertFalse(is_complete("a tree"))
        self.assertFalse(is_complete("a tree what"))
        self.assertTrue(is_complete("a tree what time is it"))
        self.assertTrue(is_complete("private talk"))

    @patch("builtins.print")
    def test_stop_ends_a_timer_message(self, _):
        speaker = LongSpeaker()
        read = make_wake_reader(FakeListener("a tree stop"), self.wake, speaker, Router())
        self.assertEqual(read(), "")
        self.assertTrue(speaker.stopped.is_set())
        # When the Pi is quiet, "stop" is a normal command.
        self.assertEqual(self.read("a tree stop"), "stop")

    @patch("builtins.print")
    def test_stoppable_say(self, _):
        def calls(text, *heard):
            class Listener:
                def spot(self, words, own_words):
                    for word in heard:
                        if isinstance(word, Exception):
                            raise word
                        yield word
                    while True:
                        time.sleep(0.01)
                        yield None

            speaker = LongSpeaker()
            wake = WakeWord(["computer"])
            with patch("assistant.main.QUIET_PIECES", 3):
                make_stoppable_say(Listener(), wake, speaker)(text)
            return speaker.calls

        self.assertEqual(calls("The news."), [])
        self.assertEqual(calls("The news.", None, "stop"), ["stop"])
        self.assertEqual(calls("The news.", "computer stop"), ["stop"])
        self.assertEqual(calls("The news.", "computer", None, "stop"), ["pause", "stop"])
        self.assertEqual(calls("The news.", "computer"), ["pause", "resume"])
        # The Pi said these words itself.
        self.assertEqual(calls("A computer joke.", "computer"), [])
        self.assertEqual(calls("Rain will stop.", "stop"), [])
        # But not while it is quiet.
        self.assertEqual(calls("Rain will stop.", "computer", "stop"), ["pause", "stop"])
        # A mic problem does not cut the answer.
        with self.assertLogs("assistant.main", "ERROR"):
            self.assertEqual(calls("The news.", RuntimeError("no mic")), ["resume"])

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
                with patch("assistant.wake.config.WAKE_WORD", "atri, computer"):
                    self.assertEqual(load_sounds(), [*sounds, "computer"])


if __name__ == "__main__":
    unittest.main()
