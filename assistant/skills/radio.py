"""Plays free internet radio."""

import atexit
import re
import subprocess
import threading

from ..web import is_working
from .base import Skill

# Name to say, and the address of the stream. The first one plays first.
STATIONS = [
    ("Hindi Gold Radio", "https://azuracast.vibesounds.in:8010/radio.mp3"),
    ("Bollywood 2010s", "https://drive.uber.radio/uber/bollywood2010s/icecast.audio"),
    ("Radio Bolly FM", "http://stream.radiobollyfm.in:8201/hd"),
]
# Percent of the speaker volume. If the music is loud, the Pi cannot hear you.
MUSIC_VOLUME = 35

MUSIC = re.compile(r"\b(music|radio|songs?|station)\b")
STOP = re.compile(r"\b(stop|off)\b")
NEXT = re.compile(r"\b(next|change|another)\b")
PREVIOUS = re.compile(r"\b(previous|back)\b")
PLAY = re.compile(r"\b(play|start|on)\b")


def start_player(url):
    return subprocess.Popen(
        ["ffplay", "-nodisp", "-vn", "-loglevel", "error",
         "-volume", str(MUSIC_VOLUME),
         "-reconnect", "1", "-reconnect_streamed", "1", "-reconnect_delay_max", "10",
         url],
        stdin=subprocess.DEVNULL,
    )


class RadioSkill(Skill):
    phrases = [
        "play music", "stop the music", "play the radio", "stop the radio",
        "next station", "previous station",
    ]

    def __init__(self):
        self._lock = threading.Lock()
        self._station = 0
        self._on = False  # True if the user wants music.
        self._player = None
        self._paused_by = set()
        atexit.register(self._stop_player)

    def matches(self, text):
        return bool(MUSIC.search(text))

    def is_complete(self, text):
        return any(words.search(text) for words in (STOP, NEXT, PREVIOUS, PLAY))

    def handle(self, text):
        if STOP.search(text):
            was_on = self._on
            self._on = False
            self._update()
            return "Music stopped." if was_on else "There is no music playing."
        if NEXT.search(text):
            return self._choose(self._station + 1)
        if PREVIOUS.search(text):
            return self._choose(self._station - 1, step=-1)
        if PLAY.search(text):
            return self._choose(self._station)
        return "Say play music, stop the music, next station, or previous station."

    def pause(self, who):
        self._paused_by.add(who)
        self._update()

    def resume(self, who):
        self._paused_by.discard(who)
        self._update()

    def _choose(self, first, step=1):
        """Use the first station that works. The music starts after the reply.

        step is 1 to look forward in the list, and -1 to look back.
        """
        for tries in range(len(STATIONS)):
            number = (first + tries * step) % len(STATIONS)
            name, url = STATIONS[number]
            if is_working(url):
                self._stop_player()
                self._station = number
                self._on = True
                self._update()
                return f"Playing {name}."
        return "Sorry, no radio station is working now."

    def _update(self):
        """Start or stop the player, to match what is wanted."""
        with self._lock:
            wanted = self._on and not self._paused_by
            playing = self._player is not None and self._player.poll() is None
            if wanted and not playing:
                self._player = start_player(STATIONS[self._station][1])
            elif playing and not wanted:
                self._kill()

    def _stop_player(self):
        with self._lock:
            self._kill()

    def _kill(self):
        if self._player is not None:
            self._player.kill()
            self._player.wait()
            self._player = None
