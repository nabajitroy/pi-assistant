import io
import json
import subprocess
import sys
import threading
import time
import unittest

from assistant.listen import CHUNK_BYTES, Listener


class FakeMic:
    def __init__(self, chunks):
        self.stdout = io.BytesIO(bytes(CHUNK_BYTES * chunks))
        self.stopped = False

    def kill(self):
        self.stopped = True

    def wait(self):
        pass


class FakeCleaner:
    """Every piece is loud, unless a list of loudness values is given."""

    def __init__(self, loudness=()):
        self.values = list(loudness)
        self.loudness = 100

    def start(self):
        pass

    def clean(self, chunk):
        if self.values:
            self.loudness = self.values.pop(0)
        return chunk


class FakeRecognizer:
    """Hears one result per chunk. None means the person is still talking."""

    def __init__(self, results, final=""):
        self.results = list(results)
        self.final = final

    def AcceptWaveform(self, chunk):
        self.now = self.results.pop(0) if self.results else None
        return self.now is not None

    def Result(self):
        return json.dumps({"text": self.now})

    def PartialResult(self):
        return json.dumps({"partial": ""})

    def Reset(self):
        pass

    def FinalResult(self):
        return json.dumps({"text": self.final})


class ListenTest(unittest.TestCase):
    def listen(self, recognizer, chunks=100, **options):
        self.mic = FakeMic(chunks)
        listener = Listener(
            new_recognizer=lambda: recognizer,
            open_mic=lambda: self.mic,
            cleaner=FakeCleaner(),
        )
        return listener.listen(**options)

    def test_skips_silence_and_returns_speech(self):
        ready = []
        text = self.listen(
            FakeRecognizer([None, "", None, "what time is it"]),
            on_ready=lambda: ready.append(True),
        )
        self.assertEqual(text, "what time is it")
        self.assertEqual(ready, [True])
        self.assertTrue(self.mic.stopped)

    def test_skips_sound_while_the_pi_talks(self):
        talking = [True, True, False]
        ready = []
        text = self.listen(
            FakeRecognizer(["weather"]),
            chunks=3,
            skip_while=lambda: talking.pop(0),
            on_ready=lambda: ready.append(len(talking)),
        )
        self.assertEqual(text, "weather")
        self.assertEqual(ready, [0])

    def test_waits_for_the_rest_of_the_sentence(self):
        text = self.listen(
            FakeRecognizer(["what", None, "time is it"]),
            is_complete=lambda text: "time" in text,
        )
        self.assertEqual(text, "what time is it")

    def test_unfinished_sentence_does_not_wait_forever(self):
        text = self.listen(
            FakeRecognizer(["what"], final="now"),
            max_seconds=None,
            is_complete=lambda text: False,
        )
        self.assertEqual(text, "what now")

    def test_stops_after_max_seconds(self):
        text = self.listen(FakeRecognizer([], final="weather"), max_seconds=2)
        self.assertEqual(text, "weather")

    def test_quiet_sound_is_not_sent_to_vosk(self):
        sizes = []

        class Recognizer(FakeRecognizer):
            def AcceptWaveform(self, chunk):
                sizes.append(len(chunk) // CHUNK_BYTES)
                return False

        listener = Listener(
            new_recognizer=lambda: Recognizer([], final="weather"),
            open_mic=lambda: FakeMic(30),
            cleaner=FakeCleaner([1] * 10 + [50] * 2 + [1] * 18),
        )
        self.assertEqual(listener.listen(max_seconds=None), "weather")
        # 3 pieces from before, then the loud ones, then 6 quiet ones.
        self.assertEqual(sizes, [4] + [1] * 7)

    def test_unknown_words_are_removed(self):
        text = self.listen(FakeRecognizer(["[unk]", "[unk] what time is it"]))
        self.assertEqual(text, "what time is it")

    def test_spot(self):
        self.mic = FakeMic(4)
        asked = []
        results = [None, "the news", "[unk] computer", "the computer stop"]
        listener = Listener(
            new_recognizer=lambda phrases: asked.extend(phrases) or FakeRecognizer(results),
            open_mic=lambda: self.mic,
            cleaner=FakeCleaner(),
        )
        words = ["computer stop", "stop", "computer"]
        heard = listener.spot(words, ["the", "news"])
        self.assertEqual(
            [next(heard) for _ in range(4)], [None, None, "computer", "computer stop"]
        )
        self.assertEqual(asked, [*words, "the", "news"])
        with self.assertRaises(RuntimeError):
            next(heard)  # The mic stopped.
        self.assertTrue(self.mic.stopped)

    def test_unplugged_mic_is_an_error(self):
        with self.assertRaises(RuntimeError):
            self.listen(FakeRecognizer([]), chunks=0)
        self.assertTrue(self.mic.stopped)

    def test_stuck_recorder_does_not_block(self):
        # Like pw-record when the Pi is slow: full pipe, ignores "terminate".
        code = (
            "import signal, sys\n"
            "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
            "while True: sys.stdout.buffer.write(bytes(6400))\n"
        )
        mic = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE)
        watchdog = threading.Timer(10, mic.kill)
        watchdog.start()
        self.addCleanup(watchdog.cancel)
        start = time.monotonic()
        listener = Listener(
            new_recognizer=lambda: FakeRecognizer(["weather"]),
            open_mic=lambda: mic,
            cleaner=FakeCleaner(),
        )
        self.assertEqual(listener.listen(), "weather")
        self.assertLess(time.monotonic() - start, 8)


if __name__ == "__main__":
    unittest.main()
