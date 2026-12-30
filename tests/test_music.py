import signal
import threading
import unittest
from unittest.mock import patch

from assistant.music import SERVICES
from assistant.music.audius import AudiusService, make_name
from assistant.music.radio import STATIONS as ALL_STATIONS
from assistant.router import Router
from assistant.skills.music import MusicSkill

STATIONS = ALL_STATIONS["hindi"]
STOP_SIGNAL = getattr(signal, "SIGSTOP", None)


class FakeProcess:
    """Stands for ffplay."""

    def __init__(self, url):
        self.url = url
        self.frozen = False
        self.ended = threading.Event()

    def send_signal(self, number):
        self.frozen = number == STOP_SIGNAL

    def kill(self):
        self.ended.set()

    def wait(self):
        self.ended.wait(5)


def song(number, **changes):
    return {
        "id": f"id{number}", "title": f"Song_{number} \u2764", "duration": 200,
        "user": {"name": "Asha"}, "is_streamable": True, "is_stream_gated": False,
    } | changes


@unittest.skipUnless(STOP_SIGNAL, "needs Linux")
class MusicTest(unittest.TestCase):
    def setUp(self):
        self.made = []
        self.broken = set()
        self.started = threading.Semaphore(0)

        def start(url):
            self.made.append(FakeProcess(url))
            self.started.release()
            return self.made[-1]

        found = {"data": [song(1), song(2), song(3, duration=5000), song(4, is_stream_gated=True)]}
        for name, new in {
            "assistant.music.player.start_process": start,
            "assistant.music.radio.is_working": lambda url: url not in self.broken,
            "assistant.music.audius.get_json": lambda *_: found,
            "assistant.music.audius.random.shuffle": lambda _: None,
            "assistant.config.MUSIC_SERVICE": "radio",
            "assistant.music.phone.get_objects": dict,
        }.items():
            patcher = patch(name, new)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.music = MusicSkill()
        self.addCleanup(self.stop_all)

    def stop_all(self):
        for service in self.music._services.values():
            service.stop()

    def playing(self):
        return [p.url for p in self.made if not p.ended.is_set() and not p.frozen]

    def test_music_starts_after_the_reply_and_stops(self):
        self.music.pause("question")
        self.assertEqual(self.music.handle("play music"), "Playing Hindi Gold Radio.")
        self.assertEqual(self.playing(), [])
        self.music.resume("question")
        self.assertEqual(self.playing(), [STATIONS[0].url])
        self.music.pause("question")
        self.assertEqual(self.music.handle("stop the music"), "Music stopped.")
        self.music.resume("question")
        self.assertEqual(self.playing(), [])
        self.assertIn("no music", self.music.handle("stop the radio"))

    def test_same_song_goes_on_after_a_pause(self):
        self.music.handle("play popular songs")
        self.music.pause("question")
        self.music.pause("announcement")
        self.assertEqual(self.playing(), [])
        self.music.resume("announcement")
        self.assertEqual(self.playing(), [])
        self.music.resume("question")
        self.assertEqual(len(self.playing()), 1)
        self.assertEqual(len(self.made), 1)

    def test_stations_go_both_ways_and_skip_broken_ones(self):
        self.music.handle("play the radio")
        self.assertIn(STATIONS[-1].name, self.music.handle("previous station"))
        self.assertIn(STATIONS[0].name, self.music.handle("next station"))
        self.broken = {STATIONS[1].url}
        self.assertIn(STATIONS[2].name, self.music.handle("next station"))
        self.assertEqual(self.playing(), [STATIONS[2].url])
        self.broken = {station.url for station in STATIONS}
        self.assertIn("could not find", self.music.handle("next station"))
        self.assertEqual(self.playing(), [])

    def test_only_one_service_plays(self):
        self.assertEqual(self.music.handle("play relaxing music"), "Playing Song 1, by Asha.")
        self.assertIn("id1/stream", self.playing()[0])
        self.assertEqual(self.music.handle("next song"), "Playing Song 2, by Asha.")
        self.music.handle("play hindi songs")
        self.assertEqual(self.playing(), [STATIONS[0].url])

    def test_styles(self):
        cases = {
            "play romantic song": "romantic",
            "play love songs": "romantic",
            "play bangla music": "bangla",
            "play bengali songs": "bangla",
            "play michael jackson": "michael jackson",
            "play a michael jackson song": "michael jackson",
            "play english songs": "english",
            "play music": "hindi",
        }
        router = Router()
        for text, style in cases.items():
            self.assertTrue(router.understands(text), text)
            self.music.handle(text)
            self.assertEqual(self.playing(), [ALL_STATIONS[style][0].url], text)
        self.assertEqual(router.guess("play michael"), "play michael jackson")

    def test_next_station_stays_in_the_style(self):
        self.music.handle("play bangla songs")
        self.music.handle("next station")
        self.assertEqual(self.playing(), [ALL_STATIONS["bangla"][1].url])
        self.music.handle("stop the music")
        # The same style again goes on with the last station.
        self.music.handle("play bangla songs")
        self.assertEqual(self.playing(), [ALL_STATIONS["bangla"][1].url])

    def test_chosen_service_is_used_first_for_a_style(self):
        with patch("assistant.config.MUSIC_SERVICE", "audius"):
            self.music.handle("play bangla songs")
            self.assertEqual(self.playing(), [ALL_STATIONS["bangla"][0].url])
            self.music.handle("play relaxing music")
            self.assertIn("id1/stream", self.playing()[0])

    def test_service_from_settings(self):
        with patch("assistant.config.MUSIC_SERVICE", "audius"):
            self.assertIn("Song 1", self.music.handle("play music"))
        with patch("assistant.config.MUSIC_SERVICE", "typo"), self.assertLogs(level="ERROR"):
            self.assertIn("Hindi Gold", self.music.handle("play music"))

    def test_next_song_starts_by_itself_but_not_forever(self):
        with self.assertLogs(level="ERROR"):
            self.music.handle("play popular songs")
            for _ in range(3):
                self.assertTrue(self.started.acquire(timeout=5))
                self.made[-1].ended.set()  # Ends at once, so it did not work.
            for _ in range(100):
                if not self.music._current.is_on:
                    break
                threading.Event().wait(0.02)
        self.assertFalse(self.music._current.is_on)
        self.assertEqual(len(self.made), 3)

    def test_audius_only_gives_free_songs_of_normal_length(self):
        self.assertEqual(len(AudiusService().find_tracks("relaxing")), 2)
        self.assertEqual(make_name("Rain_&_Tea | don't stop (Lofi) mix 2024"), "Rain Tea don't stop Lofi mix")

    def test_words(self):
        router = Router()
        self.assertFalse(router.understands("the music"))
        self.assertTrue(router.understands("play music"))
        self.assertEqual(set(SERVICES), {"radio", "audius", "phone"})


if __name__ == "__main__":
    unittest.main()
