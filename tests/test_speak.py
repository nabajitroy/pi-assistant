import io
import unittest
import wave
from types import SimpleNamespace

from assistant.speak import LEAD_SILENCE_SECONDS, Speaker, split_sentences


class FakeVoice:
    def __init__(self):
        self.made = []

    def synthesize(self, text):
        if text == "Break.":
            raise RuntimeError("voice failed")
        self.made.append(text)
        yield SimpleNamespace(sample_rate=16000, audio_int16_bytes=b"\1\0" * 1600)


class SpeakTest(unittest.TestCase):
    def setUp(self):
        self.voice = FakeVoice()
        self.played = []
        self.speaker = Speaker(voice=self.voice, play=self.played.append)

    def test_split_sentences(self):
        self.assertEqual(
            split_sentences("It is 2:09 PM. High of 24.5, low of 16. Bye!"),
            ["It is 2:09 PM.", "High of 24.5, low of 16.", "Bye!"],
        )
        self.assertEqual(split_sentences("  "), [])

    def test_speaks_in_order_with_silence_only_first(self):
        self.speaker.say("One. Two.")
        self.assertEqual(self.voice.made, ["One.", "Two."])
        lengths = [wave.open(io.BytesIO(d)).getnframes() for d in self.played]
        self.assertEqual(lengths, [1600 + int(16000 * LEAD_SILENCE_SECONDS), 1600])

    def test_repeated_sentence_is_made_once(self):
        self.speaker.say("Hello.")
        self.speaker.say("Hello.")
        self.assertEqual(self.voice.made, ["Hello."])
        self.assertEqual(len(self.played), 2)

    def test_prepared_text_is_not_made_again(self):
        self.speaker.prepare("Yes.")
        self.assertEqual(self.played, [])
        self.speaker.say("Yes.")
        self.assertEqual(self.voice.made, ["Yes."])

    def test_voice_error_is_reported(self):
        with self.assertRaises(RuntimeError):
            self.speaker.say("One. Break.")


if __name__ == "__main__":
    unittest.main()
