import io
import threading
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


class FakePlayer:
    """Plays at once, or until kill() if it is long."""

    def __init__(self, played, long=False):
        self.played = played
        self.started = threading.Event()
        self.killed = threading.Event()
        self.long = long
        self.returncode = 0

    def communicate(self, data, timeout):
        self.played.append(data)
        self.started.set()
        if self.long:
            self.killed.wait(5)
            self.returncode = -9

    def kill(self):
        self.killed.set()


class SpeakTest(unittest.TestCase):
    def setUp(self):
        self.voice = FakeVoice()
        self.played = []
        self.speaker = Speaker(
            voice=self.voice, start_player=lambda: FakePlayer(self.played)
        )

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

    def test_stop(self):
        self.assertFalse(self.speaker.stop())
        player = FakePlayer(self.played, long=True)
        speaker = Speaker(voice=self.voice, start_player=lambda: player)
        talking = threading.Thread(target=speaker.say, args=("Please stop. Two. Three.",))
        talking.start()
        self.assertTrue(player.started.wait(5))
        self.assertTrue(speaker.stop())
        talking.join(5)
        self.assertFalse(talking.is_alive())
        self.assertEqual(len(self.played), 1)
        self.assertFalse(speaker.stop())

    def test_goes_on_after_a_pause(self):
        players = [FakePlayer(self.played, long=True), FakePlayer(self.played)]
        first = players[0]
        speaker = Speaker(voice=self.voice, start_player=lambda: players.pop(0))
        talking = threading.Thread(target=speaker.say, args=("One.",))
        talking.start()
        self.assertTrue(first.started.wait(5))
        speaker.pause()
        talking.join(0.2)
        self.assertTrue(talking.is_alive())
        self.assertEqual(len(self.played), 1)
        speaker.resume()
        talking.join(5)
        self.assertFalse(talking.is_alive())
        self.assertEqual(len(self.played), 2)

    def test_stop_while_paused(self):
        player = FakePlayer(self.played, long=True)
        speaker = Speaker(voice=self.voice, start_player=lambda: player)
        talking = threading.Thread(target=speaker.say, args=("One. Two.",))
        talking.start()
        self.assertTrue(player.started.wait(5))
        speaker.pause()
        speaker.stop()
        talking.join(5)
        self.assertFalse(talking.is_alive())
        self.assertEqual(len(self.played), 1)

    def test_broken_player_is_an_error(self):
        player = FakePlayer(self.played)
        player.returncode = 1
        with self.assertRaises(RuntimeError):
            Speaker(voice=self.voice, start_player=lambda: player).say("One.")


if __name__ == "__main__":
    unittest.main()
