import unittest
from unittest.mock import patch

from assistant.router import Router
from assistant.skills.radio import STATIONS, RadioSkill


class FakePlayer:
    def __init__(self, url):
        self.url = url
        self.running = True

    def poll(self):
        return None if self.running else 0

    def kill(self):
        self.running = False

    def wait(self):
        pass


class RadioTest(unittest.TestCase):
    def setUp(self):
        self.players = []
        self.broken = set()

        def start(url):
            self.players.append(FakePlayer(url))
            return self.players[-1]

        for name, new in (
            ("start_player", start),
            ("is_working", lambda url: url not in self.broken),
        ):
            patcher = patch(f"assistant.skills.radio.{name}", new)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.radio = RadioSkill()

    def playing(self):
        return [player.url for player in self.players if player.running]

    def test_music_starts_after_the_reply_and_stops(self):
        self.radio.pause("question")
        self.assertIn(STATIONS[0][0], self.radio.handle("play music"))
        self.assertEqual(self.playing(), [])
        self.radio.resume("question")
        self.assertEqual(self.playing(), [STATIONS[0][1]])
        self.assertEqual(self.radio.handle("stop the music"), "Music stopped.")
        self.radio.resume("question")
        self.assertEqual(self.playing(), [])
        self.assertIn("no music", self.radio.handle("stop the music"))

    def test_radio_means_the_same_as_music(self):
        self.radio.handle("play the radio")
        self.assertEqual(len(self.playing()), 1)
        for text in ("stop the radio", "stop radio"):
            self.assertTrue(Router().understands(text))
        self.assertEqual(self.radio.handle("stop the radio"), "Music stopped.")
        self.assertEqual(self.playing(), [])

    def test_waits_until_nobody_needs_quiet(self):
        self.radio.handle("play music")
        self.radio.pause("question")
        self.radio.pause("announcement")
        self.radio.resume("announcement")
        self.assertEqual(self.playing(), [])
        self.radio.resume("question")
        self.assertEqual(len(self.playing()), 1)

    def test_next_and_broken_stations(self):
        self.radio.handle("play music")
        self.broken = {STATIONS[1][1]}
        self.assertIn(STATIONS[2][0], self.radio.handle("next station"))
        self.assertEqual(self.playing(), [STATIONS[2][1]])
        self.assertIn(STATIONS[0][0], self.radio.handle("next station"))
        self.broken = {url for _, url in STATIONS}
        self.assertIn("no radio station", self.radio.handle("next station"))

    def test_previous_station(self):
        self.radio.handle("play music")
        self.assertIn(STATIONS[-1][0], self.radio.handle("previous station"))
        self.radio.handle("next station")
        self.assertEqual(self.playing(), [STATIONS[0][1]])
        # A broken station is skipped in the same direction.
        self.broken = {STATIONS[-1][1]}
        self.assertIn(STATIONS[-2][0], self.radio.handle("previous station"))

    def test_music_words_alone_are_not_complete(self):
        self.assertFalse(Router().understands("the music"))
        self.assertTrue(Router().understands("play music"))


if __name__ == "__main__":
    unittest.main()
